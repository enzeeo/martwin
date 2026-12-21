#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 5 ]]; then
    printf 'Usage: bash %s COMPARTMENT_OCID AVAILABILITY_DOMAIN SUBNET_OCID IMAGE_OCID PUBLIC_KEY_FILE\n' "$0" >&2
    exit 2
fi

compartment_id=$1
availability_domain=$2
subnet_id=$3
image_id=$4
public_key_file=$5
shape=VM.Standard.E2.1.Micro
instance_name=martwin-micro
max_attempts=12

if [[ ! -r $public_key_file || ( $public_key_file != *.pub && $public_key_file != *.key-public ) ]]; then
    printf 'Supply the path to a readable SSH public key file ending in .pub or .key-public.\n' >&2
    exit 2
fi

if ! command -v oci >/dev/null; then
    printf 'Run this script in Oracle Cloud Shell in your Home Region.\n' >&2
    exit 2
fi

printf 'Requesting one %s named %s in %s. Press Ctrl+C to stop.\n' \
    "$shape" "$instance_name" "$availability_domain"

for ((attempt = 1; attempt <= max_attempts; attempt++)); do
    printf '[%s] Attempt %s/%s\n' "$(date -u +%FT%TZ)" "$attempt" "$max_attempts"

    if output=$(oci compute instance list \
        --compartment-id "$compartment_id" --display-name "$instance_name" --all \
        --no-retry --output json --query "length(data[?\"lifecycle-state\" != 'TERMINATED'])" 2>&1); then
        # OCI CLI emits no output for an empty instance list.
        if [[ -n $output && $output != 0 ]]; then
            printf 'Stopped before launch. Expected zero existing instances named %s. OCI returned: %s\n' \
                "$instance_name" "$output"
            exit 1
        fi

        if output=$(oci compute instance launch \
            --compartment-id "$compartment_id" --availability-domain "$availability_domain" \
            --display-name "$instance_name" --shape "$shape" --subnet-id "$subnet_id" \
            --image-id "$image_id" --ssh-authorized-keys-file "$public_key_file" \
            --assign-public-ip true --no-retry --output json \
            --query 'data.{id:id,state:"lifecycle-state"}' 2>&1); then
            printf 'Oracle accepted the launch. Check Compute > Instances for Running.\n%s\n' "$output"
            exit 0
        fi
    fi

    if grep -qiE '"status"[[:space:]]*:[[:space:]]*429|TooManyRequests' <<< "$output"; then
        delay=600
        reason='Oracle rate limit'
    elif grep -qiF 'out of host capacity' <<< "$output"; then
        delay=300
        reason='Out of host capacity'
    else
        printf 'Stopped on an unexpected OCI error. Check Compute > Instances before rerunning.\n%s\n' \
            "$output" >&2
        exit 1
    fi

    if ((attempt < max_attempts)); then
        printf '%s. Retrying in %s seconds.\n' "$reason" "$delay"
        sleep "$delay"
    fi
done

printf 'Stopped after %s attempts. Last result: %s.\n' "$max_attempts" "$reason" >&2
exit 1
