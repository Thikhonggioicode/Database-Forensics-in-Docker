import subprocess
import time
import html

HTML_OUTPUT = "diff_table.html"

def run(cmd):
    print(f"[+] Running: {cmd}")
    subprocess.run(cmd, shell=True, check=True)

def flush_and_lock():
    print("[+] Flushing MySQL tables...")
    run("sudo docker exec -i mysql-forensics "
        "mysql -uroot -prootpass -e \"FLUSH TABLES WITH READ LOCK;\"")
    time.sleep(2)

def dump_database(filename):
    run(f"sudo docker exec mysql-forensics "
        f"mysqldump -uroot -prootpass forensics_db > {filename}")

def rollback_snapshot():
    print("[+] Rolling back snapshot...")
    run("sudo docker-compose down")
    run("sudo zfs rollback mypool/docker/mysql-data@before_changes")
    run("sudo docker-compose up -d")
    print("[✓] Waiting for MySQL container to restart...")
    time.sleep(10)

def generate_diff_html(before_file, after_file, output_file):
    with open(before_file) as bf, open(after_file) as af:
        before_lines = bf.readlines()
        after_lines = af.readlines()

    max_len = max(len(before_lines), len(after_lines))
    html_lines = [
        "<html><head><meta charset='utf-8'><style>",
        "table { border-collapse: collapse; width: 100%; font-family: monospace; }",
        "td, th { border: 1px solid #ccc; padding: 4px; }",
        "tr.diff td { background-color: #ffe6e6; }",
        "tr.same td { background-color: #f9f9f9; }",
        "</style></head><body><h2>MySQL Dump Comparison</h2><table>",
        "<tr><th>Line</th><th>before.sql</th><th>after.sql</th></tr>"
    ]

    for i in range(max_len):
        b_line = before_lines[i].rstrip("\n") if i < len(before_lines) else ""
        a_line = after_lines[i].rstrip("\n") if i < len(after_lines) else ""
        b_html = html.escape(b_line)
        a_html = html.escape(a_line)
        cls = "same" if b_line == a_line else "diff"
        html_lines.append(
            f"<tr class='{cls}'><td>{i+1}</td><td>{b_html}</td><td>{a_html}</td></tr>"
        )

    html_lines.append("</table></body></html>")
    with open(output_file, "w") as f:
        f.write("\n".join(html_lines))

    print(f"\n[✓] Diff written to: {output_file}")

def main():
    print("==[ Step 1: Flush and dump current DB (after attack) ]==")
    flush_and_lock()
    dump_database("after.sql")

    print("==[ Step 2: Rollback snapshot ]==")
    rollback_snapshot()

    print("==[ Step 3: Dump DB after rollback (before attack) ]==")
    dump_database("before.sql")

    print("==[ Step 4: Generate diff HTML ]==")
    generate_diff_html("before.sql", "after.sql", HTML_OUTPUT)
    print("💡 Open diff_table.html in your browser to view result.")

if __name__ == "__main__":
    main()
