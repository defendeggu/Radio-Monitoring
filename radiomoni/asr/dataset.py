"""
Dataset export for later fine-tuning (ASR_DATASET_DIR).

Every transmission transcribed with the ATC profile is stored as

    <dir>/audio/<name>.wav     16 kHz mono PCM, the preprocessed audio Whisper heard
    <dir>/metadata.csv         file_name,transcription,frequency,time,model,...

which the Hugging Face ``datasets`` library loads directly:

    load_dataset("audiofolder", data_dir="<dir>")

The transcriptions are automatic: correct them before training. When the WAV
files exceed ASR_DATASET_MAX_MB, the oldest entries are deleted (files and rows).
"""

import csv
import logging
import os
import re
import threading
import uuid
from typing import Any, Optional

from scipy.io import wavfile

from radiomoni.asr.preprocess import RATE, Audio, to_pcm16

logger = logging.getLogger(__name__)

FIELDS = ['file_name', 'transcription', 'frequency', 'time', 'model', 'avg_logprob', 'no_speech_prob',
          'duration', 'language', 'source_file']
_SAFE = re.compile(r'[^A-Za-z0-9._-]')


class DatasetWriter:
    def __init__(self, directory: str, max_mb: int) -> None:
        self.directory = directory
        self.audio_dir = os.path.join(directory, 'audio')
        self.csv_path = os.path.join(directory, 'metadata.csv')
        self.max_bytes = max(1, max_mb) * 1024 * 1024
        self._lock = threading.Lock()
        self._size: Optional[int] = None

    def _current_size(self) -> int:
        if self._size is None:
            self._size = sum(e.stat().st_size for e in os.scandir(self.audio_dir) if e.is_file()) \
                if os.path.isdir(self.audio_dir) else 0
        return self._size

    def add(self, audio: Audio, transcription: str, meta: dict[str, Any]) -> str:
        """Store one transmission; returns its file_name (relative to the dataset folder)."""
        source = str(meta.get('source_file') or '')
        stem = _SAFE.sub('_', os.path.splitext(os.path.basename(source))[0]) if source else ''
        name = f"{stem or uuid.uuid4().hex}.wav"
        file_name = f"audio/{name}"
        with self._lock:
            before = self._current_size()
            os.makedirs(self.audio_dir, exist_ok=True)
            path = os.path.join(self.directory, file_name)
            if os.path.exists(path):
                name = f"{os.path.splitext(name)[0]}_{uuid.uuid4().hex[:6]}.wav"
                file_name, path = f"audio/{name}", os.path.join(self.audio_dir, name)
            wavfile.write(path, RATE, to_pcm16(audio))
            size = before + os.path.getsize(path)
            new_file = not os.path.exists(self.csv_path)
            with open(self.csv_path, 'a', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='ignore')
                if new_file:
                    writer.writeheader()
                writer.writerow({**{k: meta.get(k, '') for k in FIELDS},
                                 'file_name': file_name, 'transcription': transcription})
            self._size = size
            if size > self.max_bytes:
                self._rotate()
        return file_name

    def _rotate(self) -> None:
        """Delete the oldest entries until the audio is below 90 % of the limit."""
        with open(self.csv_path, newline='', encoding='utf-8') as f:
            rows = list(csv.DictReader(f))
        size = self._current_size()
        target = int(self.max_bytes * 0.9)
        keep_from = 0
        while keep_from < len(rows) and size > target:
            path = os.path.join(self.directory, rows[keep_from]['file_name'])
            try:
                size -= os.path.getsize(path)
                os.remove(path)
            except OSError:
                pass
            keep_from += 1
        tmp = self.csv_path + '.tmp'
        with open(tmp, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='ignore')
            writer.writeheader()
            writer.writerows(rows[keep_from:])
        os.replace(tmp, self.csv_path)
        self._size = max(0, size)
        logger.info(f"ASR dataset: removed {keep_from} oldest entries (limit {self.max_bytes // 1048576} MB)")


_writers: dict[str, DatasetWriter] = {}
_writers_lock = threading.Lock()


def get_writer(directory: str, max_mb: int) -> DatasetWriter:
    with _writers_lock:
        writer = _writers.get(directory)
        if writer is None or writer.max_bytes != max(1, max_mb) * 1024 * 1024:
            writer = _writers[directory] = DatasetWriter(directory, max_mb)
        return writer
