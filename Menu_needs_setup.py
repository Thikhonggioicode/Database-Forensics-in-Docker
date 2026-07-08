import os 
import time
import re
import json
import subprocess
from datetime import datetime
import pandas as pd

# Dùng file setup... để cài dặt.
# Setup trước khi chạy chương trình 4 cần có:
# + zfs create mypool/clone
# + pandas, mysqlbinlog trên thiết bị cần chạy
# + Chạy ở quyền root hoặc sudo

# mysql_setting = {
#     "host": "localhost",
#     "port": 3306,
#     "user": "root",
#     "passwd": "rootpass"
# }

#Dataset
POOL_NAME="mypool"
DATASET="docker/mysql-data"
CLONE="clone"
FULL_DATASET=f"{POOL_NAME}/{DATASET}"
CLONE_PATH=f"{POOL_NAME}/{CLONE}"
ROLLBACK_LOG = "/var/log/sql_detected.log"
JSON_FILE = "/var/www/html/binlog_summary.json"
HTML_FILE = "/var/www/html/binlog_summary.html"
BINLOG_PATH = "/var/lib/docker/volumes/mysql-data/_data/mysql-bin.000001"

def cmd_run(cmd):
    try:
        return subprocess.check_output(cmd, shell=True, text=True).strip()
    except subprocess.CalledProcessError:
        return ""

def extract_binlog():
    output = cmd_run("zfs list -t snapshot -o name -s creation")
    lines = [line for line in output.splitlines() if line.startswith(FULL_DATASET)]
    # timez = lines[len(lines)-1].split('@')[1]
    current_path = f"{CLONE_PATH}/{int(datetime.now().timestamp() * 1_000_000)}"
    clone = cmd_run(f"zfs clone {lines[len(lines)-1]} {current_path}") #{lines[len(lines)-1].replace(DATASET+"@",CLONE+"/")}")
    bin_list = cmd_run(f"ls /{current_path}/mysql-bin.[0-9][0-9][0-9][0-9][0-9][0-9] | sort").split("\n")

    events = []

    for binl in bin_list:
        
        #pri = cmd_run(f"chmod o+r /{binl}")
        
            
        logs = cmd_run(f"mysqlbinlog --base64-output=DECODE-ROWS -v /{binl}").splitlines()
        
        timestamp = None
        database = None
        table = None
        event_type = None
        old_value = ''
        new_value = ''
        i = 0

        while i < (len(logs)):
            try:
                append_log = []
                log_pos = int(re.search(r"end_log_pos\s+(\d+)", logs[i]).group(1))
                i+=1
                

                # filter
                while str(log_pos) not in logs[i]:
                    if  logs[i].startswith('### ') or(
                        not logs[i].startswith('# ') and
                        not logs[i].startswith('SET @') and 
                        not logs[i].startswith('BEGIN') and
                        not logs[i].startswith('COMMIT') and
                        not logs[i].startswith('GRANT') and
                        not logs[i].startswith('ROLLBACK') and
                        not ('*//*!*/;') in logs[i] and 
                        not re.match(r"#\d{6}", logs[i])
                        ):
                        if 'TIMESTAMP' in logs[i]: 
                            timestamp = datetime.fromtimestamp(int((logs[i].split("=")[1]).split('/')[0].strip()))
                        else: append_log.append(logs[i].replace('###', '').replace('\n','').replace('`', '').replace('/*!*/',''))
                    i+=1
                log_str = ''.join(append_log)
                
                # event_type
                if 'DELETE' in log_str:
                    event_type = 'DELETE'
                    database, table = (log_str.split(' ')[3]).split('.')
                    old_value = (log_str.split('WHERE')[1])
                elif 'INSERT' in log_str:
                    event_type = 'INSERT'
                    database, table = (log_str.split(' ')[3]).split('.')
                    new_value = (log_str.split('SET')[1])
                elif 'UPDATE' in log_str:
                    event_type = 'UPDATE'
                    database, table = (log_str.split(' ')[2]).split('.')
                    old_value = (log_str.split('WHERE')[1]).split('SET')[0]
                    new_value = log_str.split('SET')[1]
                elif 'DROP' in log_str:
                    event_type = 'DROP'
                    query = log_str.split(' ')
                    if query[1] == 'TABLE':
                        old_value = query[2]
                    elif query[2] == 'TABLE':
                        old_value = query[3]
                
                if timestamp is not None and event_type is not None :
                
                    events.append({
                        'timestamp': timestamp,
                        'database': database,
                        'table': table,
                        'event_type': event_type,
                        'old_value': old_value.strip(),
                        'new_value': new_value.strip()
                    })
                    
                    timestamp = None
                    database = None
                    table = None
                    event_type = None
                    old_value = ''
                    new_value = ''
                
            except:
                None
            i+=1


    if os.path.exists(JSON_FILE):
        with open(JSON_FILE, "r", encoding="utf-8") as f:
            try:
                old_events = json.load(f)
                if isinstance(old_events, dict):
                    old_events = list(old_events.values())
            except Exception:
                old_events = []
    else:
        old_events = []

    def event_key(event):
        return (
            str(event['timestamp']),
            event.get('database', ''),
            event.get('table', ''),
            event.get('event_type', ''),
            event.get('old_value', ''),
            event.get('new_value', '')
        )

    old_event_keys = set(event_key(e) for e in old_events)
    unique_events = old_events.copy()
    for e in events:
        if event_key(e) not in old_event_keys:
            unique_events.append(e)
            old_event_keys.add(event_key(e))

    json_output = json.dumps(unique_events, indent=2, default=str)
    with open(JSON_FILE, "w", encoding="utf-8") as f:
        f.write(json_output)

    df = pd.DataFrame(unique_events)
    if not df.empty:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.sort_values(by='timestamp', ascending=False)

        table_style = """
        <style>
        body { font-family: Arial, sans-serif; background: #f7f7f7; }
        h2 { text-align: center; }
        table { border-collapse: collapse; margin: 20px auto; min-width: 900px; background: #fff; box-shadow: 0 2px 8px #ccc; }
        th, td { border: 1px solid #ddd; padding: 8px 12px; text-align: center}
        th { background: #0074D9; color: #fff; }
        tr:nth-child(even) { background: #f2f2f2; }
        tr:hover { background: #e6f7ff; }
        </style>
        """

        html = table_style
        html += "<h2>Binlog summary:</h2>"
        html += df.to_html(index=False, escape=False)

        with open(HTML_FILE, "w", encoding="utf-8") as f:
            f.write(html)
        print("Finsihing!!!")
    else:
        print("No events were recorded.")
    
    input("\nNhấn Enter để quay lại menu...")
    

def rollback_snapshots():
    # Lấy danh sách snapshot
    output = cmd_run("zfs list -t snapshot -o name -s creation")
    lines = [line for line in output.splitlines() if line.startswith(FULL_DATASET)]

    if not lines:
        print("\nKhông tìm thấy snapshot nào cho dataset.")
        input("Nhấn Enter để quay lại...")
        return

    print("\n==== Snapshot lits ====\n")
    labeled_snapshots = []

    for idx, line in enumerate(lines, start=1):
        if "@auto-" in line.lower():
            label = "Auto"
        elif "@manual-" in line.lower():
            label = "Manual"
        else:
            label = "Unknown"
        labeled_snapshots.append((label, line))
        print(f"{idx}. [{label}] {line}")

    try:
        choice = int(input("\nSelect snapshot (0 to cancel): "))
    except ValueError:
        print("Invalid.")
        return

    if choice == 0:
        print("Cancel Rollback.")
        return

    if 1 <= choice <= len(labeled_snapshots):
        label, selected_snap = labeled_snapshots[choice - 1]
        confirm = input(f"\nXác nhận rollback về snapshot [{label}]:\n{selected_snap}\n(Gõ 'yes' để xác nhận): ").strip()
        if confirm.lower() == "yes":
            print("\nStop Container...")
            cmd_run("sudo docker-compose down")

            print(f"\nRollback: {selected_snap}")
            cmd_run(f"sudo zfs rollback -R {selected_snap}")

            print("\nStart container...")
            cmd_run("sudo docker-compose up -d")

            print("Rollback sucessfully!")
        else:
            print("Cancel Rollback.")
    else:
        print("Wrong options.")

    input("\nNhấn Enter để quay lại menu...")


def create_manual_snapshot():
    timestamp = datetime.now().strftime("%d-%m-%Y-%S:%M:%H")
    snapshot_name = f"{FULL_DATASET}@Manual-{timestamp}"
    cmd_run(f"sudo zfs snapshot {snapshot_name}")
    print(f"=================New Snapshot=================")
    print(f"=    Snapshot {snapshot_name} đã được tạo.   =")
    print(f"==============================================")
    input("********* Nhấn Enter để quay lại menu *********")

def view_rollback_log():
    print("Log rollback & Alert:\n")
    try:
        with open(ROLLBACK_LOG, 'r') as f:
            print(f.read())
    except FileNotFoundError:
        print(f"Không tìm thấy file log: {ROLLBACK_LOG}")
    input("********* Nhấn Enter để quay lại menu *********")




def main_menu():
    while True:
        os.system("clear")
        print("==== Forensics Snapshot CLI ====")
        print("[1] Rollback_Snapshots")
        print("[2] Tạo snapshot thủ công")
        print("[3] Xem log rollback & cảnh báo")
        print("[4] Trích xuất binlog")
        print("[5] So sánh 2 snapshot")
        print("[6] Thoát")
        choice = input("\nChọn hành động: ").strip()

        if choice == "1":
            rollback_snapshots()
        elif choice == "2":
            create_manual_snapshot()
        elif choice == "3":
            view_rollback_log()
        elif choice == "4":
            extract_binlog()
        elif choice == "5":
        #     compare_snapshots()
        # elif choice == "6":
            print("Thoát chương trình.")
            break
        else:
            print("Lựa chọn không hợp lệ.")
            time.sleep(1)

if __name__ == "__main__":
    main_menu()