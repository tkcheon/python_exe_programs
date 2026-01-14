import tkinter as tk
from tkinter import messagebox, filedialog
import pandas as pd
import os

from tkinterdnd2 import DND_FILES, TkinterDnD



def validate_row_range(start, end):
    if int(end) < int(start):
        raise ValueError("끝 행은 시작 행보다 작을 수 없습니다.")

def validate_col_range(start, end):
    start_idx = col_letter_to_index(start)
    end_idx = col_letter_to_index(end)

    if end_idx < start_idx:
        raise ValueError("끝 열은 시작 열보다 작을 수 없습니다.")

def validate_row(value, label):
    if not value.isdigit():
        raise ValueError(f"{label} 행은 숫자로 입력해주세요.")

    num = int(value)
    if not (1 <= num <= 99999):
        raise ValueError(f"{label} 행은 1~99999 사이의 숫자로 입력해주세요.")

def validate_col(value, label):
    if not value.isalpha():
        raise ValueError(f"{label} 열은 알파벳만 입력해주세요.")


def col_letter_to_index(letter):
    letter = letter.upper()
    result = 0
    for char in letter:
        result = result * 26 + (ord(char) - ord('A') + 1)
    return result - 1


def handle_drop(event):
    file_path = event.data.strip("{}")

    if not file_path.lower().endswith((".xlsx", ".xls", ".csv")):
        messagebox.showerror("오류", "엑셀 파일(.xlsx, .xls, .csv)만 가능합니다.")
        return

    entry_file.delete(0, tk.END)
    entry_file.insert(0, file_path)
    drop_label.config(text="엑셀 파일 연결 완료 ✅")



def process_excel():
    try:
        file_path = entry_file.get()
        if not file_path:
            raise ValueError("엑셀 파일을 끌어와 주세요.")

        # 시트 이름 처리
        sheet_input = entry_sheet.get().strip()
        sheet_name = 0 if sheet_input == "" else sheet_input

        # 입력값 검증 
        start_row_val = entry_start_row.get()
        end_row_val = entry_end_row.get()

        start_col_val = entry_start_col.get()
        end_col_val = entry_end_col.get()

        # 행
        validate_row(start_row_val, "시작")
        validate_row(end_row_val, "끝")
        validate_row_range(start_row_val, end_row_val)

        # 열
        validate_col(start_col_val, "시작")
        validate_col(end_col_val, "끝")
        validate_col_range(start_col_val, end_col_val)

        start_row = int(start_row_val) - 1
        end_row = int(end_row_val)

        start_col = col_letter_to_index(start_col_val)
        end_col = col_letter_to_index(end_col_val) + 1

        ext = os.path.splitext(file_path)[1].lower()
        if ext in (".xlsx", ".xls"):
            df = pd.read_excel(file_path, sheet_name=sheet_name, header=None)
        elif ext == ".csv":
            try:
                df = pd.read_csv(file_path, header=None, encoding="utf-8")
            except UnicodeDecodeError:
                df = pd.read_csv(file_path, header=None, encoding="cp949")
        else:
            raise ValueError("지원되지 않는 파일 형식입니다.")

        result_df = df.iloc[start_row:end_row, start_col:end_col]

        # 행렬 변환
        if transpose_var.get():
            result_df = result_df.T

        save_path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel files", "*.xlsx")]
        )

        if save_path:
            result_df.to_excel(save_path, index=False, header=False)
            messagebox.showinfo("완료", "엑셀 파일이 저장되었습니다.")

    except Exception as e:
        messagebox.showerror("오류", str(e))


# ================= UI =================

root = TkinterDnD.Tk()
root.title("엑셀 구역 추출 도구")
root.geometry("460x420")

tk.Label(root, text="엑셀 파일 (드래그해서 놓으세요)", font=("Arial", 10, "bold")).pack(pady=(10, 5))

drop_label = tk.Label(
    root,
    text="여기로 엑셀 파일을 끌어오세요",
    relief="ridge",
    width=50,
    height=4,
    bg="#f0f0f0"
)
drop_label.pack(pady=5)

drop_label.drop_target_register(DND_FILES)
drop_label.dnd_bind("<<Drop>>", handle_drop)

entry_file = tk.Entry(root, width=60)
entry_file.pack(pady=5)

tk.Label(root, text="시트 이름 (비워두면 첫 번째 시트)").pack(pady=(10, 0))
entry_sheet = tk.Entry(root)
entry_sheet.pack()

tk.Label(root, text="시작 행 / 끝 행(1~99999)").pack(pady=(10, 0))
frame_row = tk.Frame(root)
frame_row.pack()
entry_start_row = tk.Entry(frame_row, width=8)
entry_start_row.pack(side=tk.LEFT)
tk.Label(frame_row, text="~").pack(side=tk.LEFT)
entry_end_row = tk.Entry(frame_row, width=8)
entry_end_row.pack(side=tk.LEFT)

tk.Label(root, text="시작 열 / 끝 열 (A ~ ZZ)").pack(pady=(10, 0))
frame_col = tk.Frame(root)
frame_col.pack()
entry_start_col = tk.Entry(frame_col, width=8)
entry_start_col.pack(side=tk.LEFT)
tk.Label(frame_col, text="~").pack(side=tk.LEFT)
entry_end_col = tk.Entry(frame_col, width=8)
entry_end_col.pack(side=tk.LEFT)

transpose_var = tk.BooleanVar()
tk.Checkbutton(
    root,
    text="행 ↔ 열 변환 (Transpose)",
    variable=transpose_var
).pack(pady=10)

tk.Button(
    root,
    text="구역 추출 후 저장",
    command=process_excel,
    height=2
).pack(pady=15)

root.mainloop()
