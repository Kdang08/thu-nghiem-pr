# To agent cong ty phan mem (mau thuc hanh)

Project Python nho mo phong mot team phat trien san pham bang LangGraph:

```text
Y tuong
  -> BA lap brief va acceptance criteria
  -> PM de xuat MVP va phan viec de sau
  -> CEO/ban duyet pham vi
  -> Dev lap ke hoach trien khai
  -> QA danh gia, co toi da 1 vong sua
  -> QC xac nhan business
  -> CEO/ban duyet release
```

Day la workflow agent co human-in-the-loop. Mau hien tai tao **ke hoach**; QA mac dinh chay test that tren web app dich mau, nhung khong tu sua repository, tao ticket, hay deploy. Ket qua QA chi xac nhan ung dung mau, khong phai yeu cau bat ky ban nhap vao da duoc trien khai.

## Chay local (Windows PowerShell)

Can Python 3.11 tro len.

```powershell
cd D:\my-agent\multi-agent-company
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
company-agents --idea "Them dang nhap bang Google"
```

Mac/Linux co the tao virtualenv va kich hoat theo lenh chuan cua Python.

## Chay web app dich Viet-Anh-Nhat

Ban web demo nam trong `examples\translation_web` va dung MyMemory API (khong can API key):

```powershell
cd D:\my-agent\multi-agent-company
.\.venv\Scripts\python.exe .\examples\translation_web\server.py
```

Mo `http://127.0.0.1:8000`. App ho tro dich giua tieng Viet, Anh va Nhat, gioi han 500 byte moi lan dich va phu thuoc vao quota free cua MyMemory (hien cong bo 5.000 ky tu/ngay cho truy cap an danh). Dung bo chon dong y truoc khi gui. Nut **Read aloud** doc ban dich bang giong san co tren browser/thiet bi; neu chua nghe duoc, kiem tra da cai voice tieng Viet, Anh hoac Nhat tren thiet bi chua.

## Chay CRM mau

CRM mau dung SQLite va thu vien chuan cua Python, khong can framework rieng:

```powershell
cd D:\my-agent\multi-agent-company
.\.venv\Scripts\python.exe .\examples\crm_app\server.py
```

Mo `http://127.0.0.1:8081`. Ung dung ho tro tao va xem khach hang, co hoi/giao dich, va bao cao pipeline cơ ban.

**Luu y du lieu:** MyMemory noi rang cac segment gui len co the duoc luu lau dai va chia se voi doi tac xu ly may dich. Khong gui noi dung bi mat, thong tin ca nhan, hay van ban nhay cam. App khong luu lich su dich, nhung khong the xoa du lieu da gui toi nha cung cap.

Chay test rieng cho web app (tu thu muc project):

```powershell
Set-Location .\examples\translation_web
..\..\.venv\Scripts\python.exe -m pytest -q tests
```

Mac dinh `LLM_MODE=mock`: khong can API key. QA chay test that tren `examples/translation_web`.
De thu ca vong QA mo phong loi va Dev sua:

```powershell
$env:QA_MODE = "mock"
$env:MOCK_QA_FAIL_ONCE = "true"
company-agents --idea "Them chuc nang reset mat khau"
```

Dat `QA_MODE=sample_app` de chay test that tren ung dung mau. QA dung pytest voi command va thu muc co dinh trong sample app; no khong chay lenh do LLM tao ra.

De dung model that, sua `.env`:

```text
LLM_MODE=openai
OPENAI_API_KEY=your-key
OPENAI_MODEL=gpt-4o-mini
```

Khong commit `.env` hoac API key. Model that can goi API tinh phi; workflow nay van chi tao brief/ke hoach va danh gia tu noi dung, chua thao tac tren source code.

## Test

```powershell
python -m pytest
```

## Cau truc

- `src/company_agents/schemas.py`: schema dau ra tung phong ban.
- `src/company_agents/agents.py`: BA, PM, Dev, QA, QC; mock mode hoac model OpenAI.
- `src/company_agents/workflow.py`: luong va hai diem interrupt de CEO phe duyet.
- `src/company_agents/cli.py`: CLI, tiep tuc workflow sau khi nhan quyet dinh.
- `examples/translation_web/`: web app dich Viet-Anh-Nhat dung MyMemory, co doc ban dich bang speech synthesis cua browser.
- `examples/password_reset_app/`: ung dung mau de QA chay test that.
- `tests/`: test tu choi scope va mot vong QA rework.

Checkpointer dang dung `InMemorySaver`, vi vay tam dung process se mat trang thai dang cho duyet. Khi hoc xong ban co the chuyen sang SQLite/Postgres checkpointer de luu workflow.

## Lo trinh mo rong va cong cu goi y

1. **Developer thuc thi:** tao branch rieng, gioi han tool vao workspace va yeu cau human approval truoc khi ghi file/merge. Khong cho phep agent chay lenh tuy y.
2. **QA tren san pham cua ban:** thay fixture trong `examples/password_reset_app` bang test runner gioi han cho repository muc tieu; chi danh dau pass dua tren ket qua test that, khong dua tren ke hoach do LLM viet.
3. **Tich hop cong viec:** GitHub Issues/Projects va Actions hoac Jira/Confluence; dung token quyen toi thieu va yeu cau duyet truoc khi tao/sua issue hay deploy.
4. **Quan sat:** LangSmith (quan sat LangGraph) hoac Langfuse (trace/chi phi). Bat che do chia se du lieu co chu y; khong gui source code, secret, hay du lieu khach hang toi dich vu ben ngoai neu chua duoc phe duyet.
5. **Giao dien dieu phoi:** LangGraph Studio co the giup xem graph va state khi hoc; khong can cai them de chay CLI mau.

Khong can cai plugin IDE hay dich vu ben ngoai de chay mock workflow. Chi them cac tich hop khi da ro nhu cau, quyen truy cap va chinh sach du lieu.
