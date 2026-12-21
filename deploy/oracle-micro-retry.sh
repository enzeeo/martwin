#!/usr/bin/env bash

set -u

COMPARTMENT_ID="ocid1.tenancy.oc1..aaaaaaaa23b356qyvax2k5b36yolnmi3ll2imoic42opts5vj5acuezflbrq"
REGION="ap-singapore-2"
AVAILABILITY_DOMAIN="sOqo:AP-SINGAPORE-2-AD-1"
SUBNET_ID="ocid1.subnet.oc1.ap-singapore-2.aaaaaaaacipiug6cclr5ziqayuatsdsl3bryjdsseldjjo3rdmljzfmoj4na"
IMAGE_ID="ocid1.image.oc1.ap-singapore-2.aaaaaaaausb3woil4oel2yizopom7szihy6del232jtj5imzzys3ltyzymla"
SSH_KEY="$HOME/Downloads/ssh-key-2026-12-20.key-public.pub"

INSTANCE_NAME="martwin-micro"
SHAPE="VM.Standard.E2.1.Micro"
CAPACITY_DELAY=90
RATE_LIMIT_DELAY=600

STATE_DIR="$HOME/.oci/martwin-micro-retry"
LOCK_DIR="$STATE_DIR/lock"
PENDING_FILE="$STATE_DIR/launch-pending"

if [[ ! -r "$SSH_KEY" ]]; then
    echo "Cannot read SSH public key: $SSH_KEY" >&2
    exit 1
fi

if ! command -v oci >/dev/null 2>&1; then
    echo "OCI CLI not found." >&2
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3 not found." >&2
    exit 1
fi

mkdir -p "$STATE_DIR" || exit 1

if ! mkdir "$LOCK_DIR" 2>/dev/null; then
    echo "Another copy may be running, or a previous lock remains:" >&2
    echo "$LOCK_DIR" >&2
    echo "Check for a running script before removing the lock." >&2
    exit 1
fi

cleanup() {
    rmdir "$LOCK_DIR" 2>/dev/null || true
}

trap cleanup EXIT
trap 'echo; echo "Stopped."; exit 130' INT
trap 'echo; echo "Stopped."; exit 143' TERM

is_rate_limit() {
    printf '%s\n' "$1" |
        grep -qiE '"status"[[:space:]]*:[[:space:]]*429|TooManyRequests'
}

while true; do
    echo "[$(date '+%Y-%m-%d %H:%M:%S %Z')] Checking for $INSTANCE_NAME..."

    if instances=$(
        oci compute instance list \
            --compartment-id "$COMPARTMENT_ID" \
            --display-name "$INSTANCE_NAME" \
            --region "$REGION" \
            --all \
            --no-retry \
            --output json \
            --query 'data[?"lifecycle-state" != `TERMINATED`].[id, "lifecycle-state"]' \
            2>&1
    ); then
        :
    else
        echo "$instances" >&2

        if is_rate_limit "$instances"; then
            echo "Rate limited during the instance check. Waiting $RATE_LIMIT_DELAY seconds."
            sleep "$RATE_LIMIT_DELAY"
            continue
        fi

        echo "Instance check failed. Stopping without launching." >&2
        exit 1
    fi

    # Successful empty output and an empty JSON list both mean no matches.
    if existing=$(
        printf '%s' "$instances" | python3 -c '
import json
import sys

raw = sys.stdin.read().strip()
if not raw:
    sys.exit(0)

try:
    rows = json.loads(raw)
    if not isinstance(rows, list):
        raise ValueError("Expected a JSON list")
    for row in rows:
        if (
            not isinstance(row, list)
            or len(row) != 2
            or not all(isinstance(value, str) and value for value in row)
        ):
            raise ValueError("Unexpected instance record")
        print(f"{row[0]}  {row[1]}")
except (ValueError, TypeError) as exc:
    print(f"Could not parse instance list: {exc}", file=sys.stderr)
    sys.exit(1)
'
    ); then
        :
    else
        echo "Invalid instance list response. Stopping without launching." >&2
        exit 1
    fi

    if [[ -n "$existing" ]]; then
        echo "An instance named $INSTANCE_NAME already exists:"
        echo "$existing"
        echo "Stopping without launching another instance."
        exit 0
    fi

    if [[ -e "$PENDING_FILE" ]]; then
        echo "A previous launch request may have been accepted." >&2
        echo "Stopping to avoid launching a duplicate." >&2
        echo "Check OCI Compute > Instances and the earlier request outcome." >&2
        echo "Pending marker: $PENDING_FILE" >&2
        exit 1
    fi

    echo "No existing instance found. Requesting launch..."

    if ! touch "$PENDING_FILE"; then
        echo "Could not create the pending-launch marker. Stopping." >&2
        exit 1
    fi

    if result=$(
        oci compute instance launch \
            --compartment-id "$COMPARTMENT_ID" \
            --availability-domain "$AVAILABILITY_DOMAIN" \
            --display-name "$INSTANCE_NAME" \
            --shape "$SHAPE" \
            --subnet-id "$SUBNET_ID" \
            --image-id "$IMAGE_ID" \
            --assign-public-ip true \
            --ssh-authorized-keys-file "$SSH_KEY" \
            --region "$REGION" \
            --no-retry \
            --output json \
            2>&1
    ); then
        echo "Oracle accepted the launch request:"
        echo "$result"
        echo "Check Compute > Instances for provisioning status."
        exit 0
    fi

    echo "$result" >&2

    if is_rate_limit "$result"; then
        rm -f "$PENDING_FILE"
        echo "Rate limited. Waiting $RATE_LIMIT_DELAY seconds."
        sleep "$RATE_LIMIT_DELAY"
    elif printf '%s\n' "$result" | grep -qiF 'out of host capacity'; then
        rm -f "$PENDING_FILE"
        echo "Out of host capacity. Waiting $CAPACITY_DELAY seconds."
        sleep "$CAPACITY_DELAY"
    else
        echo "Unexpected or uncertain launch error. Stopping." >&2
        echo "The pending marker remains to prevent an automatic duplicate." >&2
        echo "Check OCI Compute > Instances and the request outcome before retrying." >&2
        echo "Pending marker: $PENDING_FILE" >&2
        exit 1
    fi
done
