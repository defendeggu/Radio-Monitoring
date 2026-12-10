"""
Speech recognition profiles on top of faster-whisper.

The ATC profile (airband AM voice) adds audio preprocessing, decoding defaults
for air traffic control, a vocabulary file, a hallucination guard and an
optional dataset export. Without ASR_ATC_ENABLED nothing changes.

    profile.py     settings of the ATC profile, vocabulary file, profile choice
    preprocess.py  16 kHz mono, band-pass, level, trimming of squelch noise
    filters.py     rejection of hallucinated segments
    pipeline.py    transcription with a profile (used by VOX, jobs and the API)
    dataset.py     WAV + metadata.csv export for fine-tuning
    textnorm.py    text normalisation and token classes for the benchmark
"""
