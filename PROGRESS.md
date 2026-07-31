# Agentic Data Platform — ความคืบหน้างาน

Pipeline ข้อมูลแบบ metadata-driven — เพิ่ม Dataset ใหม่เพียงเพิ่ม config row ใน dataset_registry และสร้าง transform module ของ Dataset นั้น โดยไม่ต้องแก้ orchestration หรือ `driver.py` 

จากปัญหาของงาน Self-Healing Synthea Pipeline เดิม ที่ต้องแก้หลายส่วนทุกครั้งเมื่อ Data Source หรือ Schema เปลี่ยน เพราะมีการ hardcode schema ไว้หลาย layer ของระบบ จึงออกแบบใหม่ด้วย Adapter Pattern ให้รองรับหลาย Data Source ผ่าน Generic Pipeline เดียวกัน

## Architecture

```mermaid
flowchart TD
    A[landing/] --> B[landing_dag]
    B --> C[pipeline_dag: .expand ทับ dataset_registry]
    C --> D[validate_schema: diff_schema + register_dataset]
    D --> E[driver.py: generic dispatcher]
    E --> F[transform module ต่อ dataset]
    F --> G[(Iceberg staging)]
    G --> H[(Iceberg warehouse)]
    F --> I[(lineage_edge)]
```

## สถานะความคืบหน้า

### ส่ิ่งที่เสร็จแล้ว

| งาน | Verify แล้วยังไง |
|---|---|
| Adapter pattern schema-agnostic (Postgres/File) | 11 dataset จริงวิ่งผ่าน driver/DAG เดียวกัน ไม่มี core-code ต่างกันเลย |
| Generic driver + DAGs | `driver.py` ไม่ต้องแก้แม้แต่บรรทัดเดียวตลอด migration ทั้งก้อน (ยืนยันด้วย `git diff`) |
| Least-privilege DB role | ลอง `DELETE`/`DROP` บนตาราง Chinook + `lineage_edge` ภายใต้ role จำกัดสิทธิ์ → ถูก reject ด้วย `InsufficientPrivilege` |
| Migrate ออกจาก pandas → PySpark + Iceberg เต็มรูปแบบ | `grep` ทั้ง repo หา `import pandas` → ไม่พบเลย, trigger `pipeline_dag` ผ่าน Airflow จริง 22/22 task สำเร็จ, query Iceberg table ตรงยืนยัน row count ตรงกับ source |
| Schema drift detection (`diff_schema`) | เจอ+แก้ bug ที่ทำให้ตรวจ drift ไม่ได้เลยมาตั้งแต่เดิม (ลำดับ function ผิด) ทดสอบเพิ่ม/ลบคอลัมน์จริงผ่าน pipeline แล้วได้ `added`/`removed` ถูกต้อง |
| Landing idempotency | drop ไฟล์ซ้ำเข้า `landing/` → ยืนยัน `status: skipped` ไม่ copy ซ้ำ |
| Failure → retry → lineage | ทำ `invoice.total` ติดลบจริง → retry 3 ครั้งตาม config → `failed` → `lineage_edge` บันทึก reason ถูกต้อง |
| Validation rules (email, total, quantity, unit_price, name) | inject ข้อมูลผิดจริงทั้ง 4 dataset พร้อมกัน → error message ระบุ row/ค่าที่ผิดถูกต้องทุกตัว |

### 🔄 กำลังทำ

-  ปรับ lineage_edge ให้เก็บประวัติการทำงานแบบ append-only history เพราะตอนนี้เป็นเขียนแบบทับของเดิมอยู่ เพื่อที่จะเอาไปใช้วิเคราะห์รองรับการวิเคราะห์ย้อนหลัง และใช้เป็นพื้นฐานของ Impact Analysis และ Self-Healing

### ⬜ ยังไม่เริ่ม

- Impact Analyzer (วางแผนใช้ RAG)
- Knowledge Graph (เก็บความสัมพันธ์เชิง metadata)
- Requirement Traceability (trace การเปลี่ยนแปลงที่กระทบหลาย pipeline/report)
ปรับโครงสร้าง path
- Chatbot (query data lineage)
- Self-Healing (Part 2) — RCA, strategy library,
governance gate, EMA learning
- Automated test suite (pytest)


## 4. งานที่รอไปแก้หรือเพิ่มทีหลัง

1. **แก้ปัญหา `DELETE` permission บน `column_catalog`** 
2. **ปรับโครงสร้าง path** — แยก Module สำหรับ Metadata, Lineage และ AI เพื่อรองรับการพัฒนาในระยะถัดไป 
3. **`lineage_edge` → append-only history** — เป็น prerequisite ของทั้ง EMA learning และ Self-Healing เพราะต้องมีประวัติหลายรอบถึงจะเรียนรู้ได้
4. **Automated test suite** — ควรมีก่อนเพิ่ม complexity อีกชั้น ไม่งั้น verify ด้วยมือแบบตอนนี้จะเริ่มไม่ไหว (อนาคตเลย)
5. **Self-Healing (Part 2)** — เอางานเก่ามาประยุกต์เป็น phase ถัดไป



รายละเอียดเต็ม : [`docs/PROJECT_SUMMARY.md`](docs/PROJECT_SUMMARY.md)
