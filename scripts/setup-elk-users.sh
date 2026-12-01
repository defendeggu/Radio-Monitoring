#!/usr/bin/env bash
#
# Configure Elasticsearch: built-in user passwords, least-privilege roles/users,
# ILM policies and index templates. Idempotent — safe to run after every upgrade.
#
# Elasticsearch is not published on the host, so all calls run inside the
# container via "docker exec".

set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
ROOT="$(pwd)"
ES_CONTAINER="${ES_CONTAINER:-radio-elasticsearch}"

[[ -f .env ]] || { echo "No .env — run ./scripts/setup-env.sh first" >&2; exit 1; }
set -a; source .env; set +a

es() {  # es METHOD PATH [JSON-FILE|-]
  local method="$1" path="$2" body="${3:-}"
  if [[ -n "$body" ]]; then
    docker exec -i "$ES_CONTAINER" curl -s -o /dev/stderr -w '%{http_code}' -X "$method" \
      -u "elastic:${ELASTIC_PASSWORD}" -H 'Content-Type: application/json' \
      "http://localhost:9200${path}" --data-binary @- < "$body" 2>/dev/null
  else
    docker exec "$ES_CONTAINER" curl -s -o /dev/null -w '%{http_code}' -X "$method" \
      -u "elastic:${ELASTIC_PASSWORD}" "http://localhost:9200${path}"
  fi
}

put_json() {  # put_json METHOD PATH 'json' LABEL
  local tmp; tmp="$(mktemp)"
  printf '%s' "$3" > "$tmp"
  local code; code="$(es "$1" "$2" "$tmp")"; rm -f "$tmp"
  if [[ "$code" =~ ^2 ]]; then echo "  ok   $4"; else echo "  FAIL $4 (HTTP $code)"; FAILED=1; fi
}

put_file() {  # put_file PATH FILE LABEL
  local code; code="$(es PUT "$1" "$2")"
  if [[ "$code" =~ ^2 ]]; then echo "  ok   $3"; else echo "  FAIL $3 (HTTP $code)"; FAILED=1; fi
}

FAILED=0
echo "Waiting for Elasticsearch..."
for _ in $(seq 1 60); do
  [[ "$(es GET /_cluster/health)" == "200" ]] && break
  sleep 3
done
[[ "$(es GET /_cluster/health)" == "200" ]] || { echo "Elasticsearch not reachable" >&2; exit 1; }

echo "Built-in users"
put_json POST /_security/user/kibana_system/_password "{\"password\":\"${KIBANA_SYSTEM_PASSWORD}\"}" kibana_system
put_json POST /_security/user/logstash_system/_password "{\"password\":\"${LOGSTASH_SYSTEM_PASSWORD}\"}" logstash_system
put_json POST /_security/user/beats_system/_password "{\"password\":\"${BEATS_SYSTEM_PASSWORD}\"}" beats_system

echo "Roles"
put_json PUT /_security/role/logstash_writer '{
  "cluster": ["monitor", "manage_index_templates", "manage_ilm"],
  "indices": [{"names": ["radio-*"], "privileges": ["create_doc", "create", "index", "create_index", "auto_configure", "view_index_metadata"]}]
}' "role logstash_writer"
put_json PUT /_security/role/radio_api '{
  "cluster": ["monitor"],
  "indices": [{"names": ["radio-*"], "privileges": ["read", "view_index_metadata", "create_doc", "index", "create_index", "auto_configure"]},
              {"names": ["radio-aprsplaces-*", "radio-tracks-*"], "privileges": ["delete"]}]
}' "role radio_api"
put_json PUT /_security/role/beats_writer '{
  "cluster": ["monitor", "read_ilm", "read_pipeline", "manage_index_templates", "manage_ilm"],
  "indices": [{"names": ["radio-logs-*", "metricbeat-*", ".ds-metricbeat-*"],
               "privileges": ["create_doc", "create_index", "auto_configure", "view_index_metadata", "manage"]}]
}' "role beats_writer"

echo "Service users"
put_json PUT /_security/user/logstash_writer "{\"password\":\"${LOGSTASH_WRITER_PASSWORD}\",\"roles\":[\"logstash_writer\"],\"full_name\":\"Logstash writer\"}" logstash_writer
put_json PUT /_security/user/radio_api "{\"password\":\"${RADIO_API_PASSWORD}\",\"roles\":[\"radio_api\"],\"full_name\":\"RadioMoni API\"}" radio_api
put_json PUT /_security/user/beats_writer "{\"password\":\"${BEATS_WRITER_PASSWORD}\",\"roles\":[\"beats_writer\",\"remote_monitoring_collector\"],\"full_name\":\"Metricbeat/Filebeat\"}" beats_writer

echo "ILM policies"
for f in monitoring/elasticsearch/ilm-policies/*.json; do
  put_file "/_ilm/policy/$(basename "$f" .json)" "$ROOT/$f" "ilm $(basename "$f" .json)"
done

echo "Index templates"
for f in monitoring/elasticsearch/index-templates/*.json; do
  put_file "/_index_template/$(basename "$f" .json)" "$ROOT/$f" "template $(basename "$f" .json)"
done
# templates of older versions with conflicting patterns
for old in radio-aprs-template radio-monitoring-performance; do
  [[ "$(es DELETE "/_index_template/$old")" =~ ^(200|404)$ ]] || true
done

echo "Retention of existing indices"
# Indices already in the warm phase of 5.9 and earlier keep its cached definition (readonly,
# forcemerge): Elasticsearch does not refresh it when the running action left the policy.
# Detach and attach the policy once; ILM then places them by age with the current phases.
RETENTION_INDICES="radio-*-2*,-radio-logs-*"
explain="$(docker exec "$ES_CONTAINER" curl -s -u "elastic:${ELASTIC_PASSWORD}" \
  "http://localhost:9200/${RETENTION_INDICES}/_ilm/explain?filter_path=indices.*.phase_execution.phase_definition.actions")"
if grep -qE '"(readonly|forcemerge)"' <<<"$explain"; then
  [[ "$(es POST "/${RETENTION_INDICES}/_ilm/remove")" =~ ^2 ]] || { echo "  FAIL detach radio-retention-policy"; FAILED=1; }
  put_json PUT "/${RETENTION_INDICES}/_settings?allow_no_indices=true" \
    '{"index.lifecycle.name": "radio-retention-policy"}' "phases of the current radio-retention-policy"
fi
# The age for ILM comes from the date in the index name (radio-aprs-2026.08.02), not from the
# day the index was created: data copied in later (aprs-stats sync, tracks of older days) is
# deleted 90 days after the day it belongs to. New indices get this from the templates
# (parse_origination_date); Elasticsearch parses the name only when it creates an index, so
# indices of earlier versions get the date set here, one call per day.
days="$(docker exec "$ES_CONTAINER" curl -s -u "elastic:${ELASTIC_PASSWORD}" \
  "http://localhost:9200/_cat/indices/radio-*-2*?h=index&expand_wildcards=open,hidden" \
  | grep -oE '[0-9]{4}\.[0-9]{2}\.[0-9]{2}$' | sort -u || true)"
set_days=0
for day in $days; do
  ms="$(date -u -d "${day//./-}" +%s)000"
  code="$(es PUT "/radio-*-${day}/_settings" <(printf '{"index.lifecycle.origination_date": %s}' "$ms"))"
  if [[ "$code" =~ ^2 ]]; then set_days=$((set_days + 1)); else echo "  FAIL origination date $day (HTTP $code)"; FAILED=1; fi
done
echo "  ok   age from the index name ($set_days days of indices)"

# Up to 5.9 the warm phase made daily indices read-only after 7 days. Data for older days that
# arrives later (aprs-stats sync, aprs.fi import, aprs_reparse) failed on them, and the aprs-stats
# sync kept retrying the same packet. The warm phase no longer does that; lift the old blocks.
put_json PUT "/radio-*-2*/_settings?allow_no_indices=true" '{"index.blocks.write": false}' \
  "daily indices writable (no read-only warm phase)"

# The stack is a single node (discovery.type=single-node): a replica can never be assigned and
# leaves the cluster yellow. Indices created before their template (radio-repeaters had none
# up to 5.9.2, aprs-stats data that arrived before 5.8.0's templates) got the default of one.
put_json PUT "/radio-*/_settings?allow_no_indices=true" '{"index.number_of_replicas": 0}' \
  "no replicas (single node)"

# Aircraft tags (5.10): RadioMoni writes tags / tag / tag_color into existing ADS-B documents and
# tracks too. radio-tracks-* has no dynamic mapping; without the fields there a tag filter finds no track.
put_json PUT "/radio-adsb-*,radio-tracks-*/_mapping?allow_no_indices=true" \
  '{"properties": {"tags": {"type": "keyword"}, "tag": {"type": "keyword"}, "tag_color": {"type": "keyword"}}}' \
  "fields tags / tag / tag_color (aircraft tags)"

# Daily Metricbeat data streams of 5.9 and earlier (metricbeat-2026.11.20): they have no lifecycle,
# Metricbeat now writes to metricbeat-radiomoni. Delete those older than its 7 days retention.
cutoff="$(date -u -d '-7 days' +%Y.%m.%d)"
legacy="$(docker exec "$ES_CONTAINER" curl -s -u "elastic:${ELASTIC_PASSWORD}" \
  "http://localhost:9200/_data_stream/metricbeat-20*?filter_path=data_streams.name" \
  | grep -oE 'metricbeat-[0-9]{4}\.[0-9]{2}\.[0-9]{2}' || true)"
for ds in $legacy; do
  [[ "${ds#metricbeat-}" < "$cutoff" ]] || { echo "  keep $ds (less than 7 days old, deleted by a later run)"; continue; }
  code="$(es DELETE "/_data_stream/$ds")"
  if [[ "$code" =~ ^2 ]]; then echo "  ok   deleted $ds"; else echo "  FAIL delete $ds (HTTP $code)"; FAILED=1; fi
  legacy="${legacy//$ds/}"
done
# their template, once none of them is left (Metricbeat now loads metricbeat-radiomoni)
if [[ -z "${legacy//[[:space:]]/}" ]]; then
  [[ "$(es DELETE /_index_template/metricbeat)" =~ ^(200|404)$ ]] || true
fi

if [[ $FAILED == 1 ]]; then
  echo "Some steps failed — see above." >&2
  exit 1
fi
echo "Elasticsearch configured."
