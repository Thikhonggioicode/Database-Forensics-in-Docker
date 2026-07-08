#!/bin/bash/

#Auth:--Stew--
#This is an automation script 0x53746577
# === BOT ===
BOT_TOKEN="7830836034:AAFizSLUmrfr914-MlpgxXPWJMayaEo12Ms"
CHAT_ID="YOUR_CHAT_ID"
LOG_FILE="/var/lib/docker/volumes/mysql-data/_data/general.log"
KEYWORDS=("delete" "drop" "alter" "insert")
FULL_DATASET="mypool/docker/mysql-data"
SNAPSHOT_PREFIX=("Auto-" "Manual-")

# === Alert Telegram ===
send_telegram() {
    local message="$1"
    curl -s -X POST "https://api.telegram.org/bot${BOT_TOKEN}/sendMessage" \
         -d chat_id="${CHAT_ID}" \
         -d text="$message" > /dev/null
}


# === Rollback Recent Snapshot ===
rollback_to_latest_snapshot() {
    latest_snapshot=$(zfs list -t snapshot -o name -s creation | grep "${FULL_DATASET}@" | grep -E "(Auto|Manual)-" | tail -n 1)

    if [[ -n "$latest_snapshot" ]]; then
        send_telegram "Rollback initiated to snapshot: $latest_snapshot"
        echo "[+] Stopping container..."
        sudo docker-compose down
        echo "[+] Rolling back to $latest_snapshot..."
        sudo zfs rollback -r "$latest_snapshot"
        echo "[+] Starting container..."
        sudo docker-compose up -d
        send_telegram "Rollback to snapshot completed: $latest_snapshot"
    else
        send_telegram "No snapshot found to rollback!"
    fi
}

# === Hàm Trigger Blacklist Query ===
tail -F "$LOG_FILE" | while read -r line; do
    lower_line=$(echo "$line" | tr '[:upper:]' '[:lower:]')
    for keyword in "${KEYWORDS[@]}"; do
        if [[ "$lower_line" == *"$keyword"* ]]; then
            send_telegram "[ALERT] (;° ロ°) Suspicious SQL detected: !!!$line!!!!"
            rollback_to_latest_snapshot
            break
        fi
    done
done