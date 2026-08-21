# RPC HOIARR Non-Clinical Dashboard — XLSX Upload Version

Streamlit app for HOIARR analysis of RPC **Non-Clinical incidents**.

## Key design

- **No hospital incident dataset is stored in this repository.**
- User uploads the current RPC `.xlsx` export in the app.
- The app detects the worksheet/header automatically, validates the RPC structure, and processes the file in the current Streamlit session.
- The Local Risk Dictionary remains version-controlled as `local_risk_dictionary.json`.
- Output: Overview, 5×5 Risk Matrix, Risk Register, Occurrence Intelligence, Incident Explorer, and Mapping Review.

## Expected source columns

Required:
- `วัน-เวลาเกิดเหตุ`
- `ประเด็นปัญหา`
- `รหัสอุบัติการณ์ความเสี่ยง`
- `ระดับความรุนแรง`

The standard RPC export may also include:
- `เลขที่ IR`
- `หน่วยงานผู้รายงาน`
- `บรรยายเหตุการณ์`
- `การแก้ปัญหาเบื้องต้น`
- `หน่วยงานที่ได้รับ IR`
- `หน่วยงานที่เกี่ยวข้อง`
- `ประเภทความเสี่ยง`
- `อุบัติการณ์ความเสี่ยง`

The worksheet name does not need to be `Sheet1 (2)`. The app scans the first 15 rows of each worksheet to locate the RPC header.

## HOIARR rules

- Impact: Negligible=1, Minor=2, Moderate=3, Major=4, Extreme=5
- Frequency 1: `<2` events/month
- Frequency 2: `2–<4`
- Frequency 3: `4–<7`
- Frequency 4: `7–28`
- Frequency 5: `>28`
- One Local Risk appears once in the Risk Matrix using **maximum Impact × Frequency Level**.
- Frequency denominator = observed calendar months in the selected year period.

## Local run

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Render

Either deploy with the included `render.yaml` (Blueprint) or create a Python Web Service:

Build command:
```bash
pip install -r requirements.txt
```

Start command:
```bash
streamlit run app.py --server.address 0.0.0.0 --server.port $PORT
```

## Privacy

The repository `.gitignore` excludes `.xlsx`, `.xls`, `.csv`, and `.csv.gz` to reduce the risk of accidentally committing hospital incident data. The application code does not save uploaded incident files into the Git repository.

## Render: important settings

Deploy this repository as a **Web Service** (not Static Site).

If creating the service manually, use:

- Runtime: Python
- Build Command: `python -m pip install --upgrade pip && python -m pip install -r requirements.txt`
- Start Command: `python -m streamlit run app.py --server.address=0.0.0.0 --server.port=$PORT --server.headless=true`
- Health Check Path: `/_stcore/health`

The repository root must contain `app.py`, `rpc_logic.py`, `requirements.txt`, and `render.yaml` directly. If the files are inside a subfolder in GitHub, set Render **Root Directory** to that subfolder.

If Render shows only `Not Found`, verify first that the service type is **Web Service** and that the public URL belongs to this service rather than an older/static service.
