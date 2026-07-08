# Database Forensics & Insider Breach Recovery

## 1. Introduction
This project provides an automated security solution designed to address data recovery and digital forensics challenges in Docker environments following insider breaches. The solution focuses on data reconstruction and event timeline generation, even in scenarios where an attacker has attempted to conceal their activities by deleting logs (audit logs) or critical data on the server.

## 2. Architecture
The model integrates "state-in-time" snapshots (ZFS snapshots) with "immutable transaction logs" (MySQL Binlog) stored securely off-host, enabling high-fidelity data restoration.

## 3. Technology Stack
* **ZFS Snapshot:** Captures filesystem states at the block level before and after an event, allowing for detailed physical data comparison.
* **MySQL Binlog:** Records every transaction; logs are automatically shipped to external Object Storage to prevent tampering by an insider.
* **Python Scripts:**
    * `binlog_replay`: Utilizes `mysqlbinlog` to read and replay transaction logs to reconstruct SQL statements.
    * `snapshot_diff`: Leverages `difflib` to compare snapshots and pinpoint specific file or data-row changes.
* **Automation (n8n):** Orchestrates instant alerts (Discord/Zalo/Email) upon the detection of unauthorized deletion events.

## 4. Operational Workflow
1. **Snapshot:** The system periodically creates ZFS snapshots to preserve the filesystem state.
2. **Binlog Shipping:** Transaction logs are continuously mirrored to secure Object Storage.
3. **Incident:** An insider deletes data and attempts to wipe logs on the primary server.
4. **Recovery:**
    * Python scripts compare snapshots to identify affected data ranges.
    * The `binlog_replay` script reconstructs lost SQL statements from the secure Object Storage.
5. **Reporting:** The system generates an HTML timeline report and facilitates automated data restoration.

## 5. Key Results
* **Data Recovery:** Achieves >= 99% record recovery rate.
* **Event Timeline:** Produces an intuitive HTML report detailing every unauthorized data modification.
* **Automation:** Reduces incident response time through instant, webhook-based alerting.

## 6. Team & Contributors

This project was a collaborative effort, with each member focusing on a critical component of the database forensic and recovery pipeline:

*   **Vũ (System Orchestration & Integration):** Designed the overall system architecture, configured N8N workflows, integrated all modules into a unified recovery process[cite: 1], and managed final project reporting[cite: 1].
*   **Thi (Log Analysis & Automated Response):** Developed the logic to identify malicious DELETE/UPDATE queries, built the automated rollback scripts, and simulated attacker scenarios using Bash scripts.
*   **Phước (Binlog Processing & Data Normalization):** Analyzed MySQL binlogs to extract deletion behavior, standardized log formats for webhooks, and reconstructed lost DELETE queries to support recovery.
*   **Điền (Snapshot Comparison & Physical Tracking):** Managed ZFS snapshot lifecycle (@before/@after), implemented snapshot differential analysis using `zfs diff`, and developed the HTML output for visual data comparison.
*   **Dương (Environment & Testing):** Orchestrated the Docker-compose environment, generated sample datasets (10,000+ records), and conducted full-scale system testing to validate the $\ge 99\%$ recovery accuracy.
---
*This project is designed to enhance system resilience against malicious insider threats.*