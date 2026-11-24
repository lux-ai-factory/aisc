#!/usr/bin/env bash
#
# DEV ONLY — wipe the dev database down to the project(s) and the user/membership.
#
# Keeps: aisc_backend_project, aisc_backend_projectmember, and the Django/account
# auth tables (so you stay signed in). Clears everything else: components and the
# AI system, project settings/secrets, plugin installs and configs, evaluations and
# their inputs/observations/measurements/artifacts, and the optional-domain data.
#
# Run after the stack is up (uses the running postgres container):
#
#   scripts/reset-dev-db.sh
#
# Honours POSTGRES_CONTAINER / POSTGRES_USER / POSTGRES_DB if set.
set -euo pipefail

CONTAINER="${POSTGRES_CONTAINER:-postgres}"
DB_USER="${POSTGRES_USER:-aisc-postgres-user}"
DB_NAME="${POSTGRES_DB:-aisc}"

# Everything that is NOT the project/user. TRUNCATE ... CASCADE is safe here: no
# kept table references a cleared one.
TABLES=(
  aisc_backend_aicomponent
  aisc_backend_aisystem
  aisc_backend_allowedhost
  aisc_backend_artifact
  aisc_backend_derived
  aisc_backend_direct
  aisc_backend_evaluation
  aisc_backend_evaluationinput
  aisc_backend_evaluationplugin
  aisc_backend_measurement
  aisc_backend_metric
  aisc_backend_metriccategory
  aisc_backend_metriccategory_metrics
  aisc_backend_observation
  aisc_backend_plugin
  aisc_backend_pluginconfig
  aisc_backend_pluginconfigprojectconfig
  aisc_backend_projectconfig
  aisc_backend_system
  aisc_backend_systemversion
  aisc_control_objectives_controlobjective
  aisc_control_objectives_evidencelink
  aisc_control_objectives_evidencereview
  aisc_control_objectives_objectiveprofile
  aisc_control_objectives_objectiveset
  aisc_control_objectives_objectivesetversion
  aisc_control_objectives_risk
  aisc_control_objectives_riskobjectivemapping
  aisc_control_objectives_riskversion
  aisc_controls_controlquestion
  aisc_controls_controlsource
  aisc_controls_controltemplate
  aisc_controls_projectchecklist
  aisc_controls_submission
  aisc_controls_submissionanswer
  aisc_qualification_cardcomponentlink
  aisc_qualification_qualification
  aisc_qualification_questionnaire
  aisc_qualification_questionnaireversion
  aisc_report_projectreportsettings
  aisc_report_report
  aisc_report_reportlayout
)

LIST=$(IFS=,; echo "${TABLES[*]}")

# Only truncate the tables that actually exist (a lean install omits some apps).
EXISTING=$(docker exec "$CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -t -A -c \
  "select tablename from pg_tables where schemaname='public';" || true)

PRESENT=()
for t in "${TABLES[@]}"; do
  if grep -qx "$t" <<< "$EXISTING"; then PRESENT+=("$t"); fi
done
LIST=$(IFS=,; echo "${PRESENT[*]}")

echo "Clearing ${#PRESENT[@]} tables (keeping project + user)…"
docker exec "$CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -v ON_ERROR_STOP=1 \
  -c "TRUNCATE TABLE $LIST RESTART IDENTITY CASCADE;" >/dev/null

echo "Done. Projects kept:"
docker exec "$CONTAINER" psql -U "$DB_USER" -d "$DB_NAME" -t -A \
  -c "select name || ' (' || pid || ')' from aisc_backend_project;"
