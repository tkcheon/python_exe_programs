import numpy as np
import tkinter as tk
import plotly.graph_objects as go
import os
from scipy import signal
from scipy.io import wavfile
from tkinter import filedialog, messagebox
from plotly.subplots import make_subplots

# ---------- 신호 처리 유틸 함수들 ----------

def next_pow2(n: int) -> int:
    """n 이상인 가장 가까운 2의 거듭제곱"""
    N = 1
    while N < n:
        N *= 2
    return N

def fft_xcorr(y: np.ndarray, x: np.ndarray) -> np.ndarray:
    """
    FFT 기반 cross-correlation (mode='full').
    R_yx[k] = sum_n y[n] x[n-k]
    """
    Ny = len(y)
    Nx = len(x)
    L = Ny + Nx - 1
    Nfft = next_pow2(L)

    X = np.fft.fft(x, Nfft)
    Y = np.fft.fft(y, Nfft)

    # circular correlation (zero-padding으로 linear에 근접)
    corr_circ = np.fft.ifft(Y * np.conj(X))
    # linear correlation 형태로 재배열
    corr = np.concatenate((corr_circ[-(Nx - 1):], corr_circ[:Ny]))
    return corr[:L].real

def compute_frf(x: np.ndarray, y: np.ndarray, fs: int):
    """
    FRF: H(f) = Y(f) / X(f) 계산
    x: 입력, y: 출력(반응)
    """
    N = len(x)
    Nfft = next_pow2(N)

    X = np.fft.rfft(x, Nfft)
    Y = np.fft.rfft(y, Nfft)

    H = Y / (X + 1e-12)
    freqs = np.fft.rfftfreq(Nfft, d=1.0 / fs)
    mag = 20 * np.log10(np.abs(H) + 1e-12)
    phase = np.unwrap(np.angle(H))

    return freqs, mag, phase

def butter_hpf(signal_data, cutoff_freq, fs, order=4):
    nyquist = 0.5 * fs
    normal_cutoff = cutoff_freq / nyquist
    if normal_cutoff >= 1.0 or normal_cutoff <= 0.0:
        return signal_data
    b, a = signal.butter(order, normal_cutoff, btype='high', analog=False)
    y = signal.filtfilt(b, a, signal_data)
    return y

def butter_lpf(signal_data, cutoff_freq, fs, order=4):
    nyquist = 0.5 * fs
    normal_cutoff = cutoff_freq / nyquist
    if normal_cutoff >= 1.0 or normal_cutoff <= 0.0:
        return signal_data
    b, a = signal.butter(order, normal_cutoff, btype='low', analog=False)
    y = signal.filtfilt(b, a, signal_data)
    return y

# ---------- GUI 애플리케이션 클래스 ----------

class DelayAnalyzerApp:
    def __init__(self, master):
        self.master = master
        master.title("WAV Delay & FRF Analyzer (Python GUI)")


        self.input_path = None
        self.output_path = None

        # 입력 파일 선택
        self.btn_input = tk.Button(master, text="입력 WAV 선택", command=self.load_input)
        self.btn_input.grid(row=0, column=0, padx=10, pady=10, sticky="w")

        self.lbl_input = tk.Label(master, text="(선택 안 됨)")
        self.lbl_input.grid(row=0, column=1, padx=10, pady=10, sticky="w")

        # 반응 파일 선택
        self.btn_output = tk.Button(master, text="반응 WAV 선택", command=self.load_output)
        self.btn_output.grid(row=1, column=0, padx=10, pady=10, sticky="w")

        self.lbl_output = tk.Label(master, text="(선택 안 됨)")
        self.lbl_output.grid(row=1, column=1, padx=10, pady=10, sticky="w")

        self.var_invert = tk.BooleanVar()
        self.chk_invert = tk.Checkbutton(master, text="반응 신호 역상 적용", variable=self.var_invert)
        self.chk_invert.grid(row=2, column=2, padx=10, pady=10)

        # 분석 실행 버튼
        self.btn_analyze = tk.Button(master, text="분석하기", command=self.analyze)
        self.btn_analyze.grid(row=2, column=0, padx=10, pady=10, sticky="w")

        # 결과 텍스트 박스
        self.txt_result = tk.Text(master, height=8, width=70)
        self.txt_result.grid(row=3, column=0, columnspan=3, padx=10, pady=10)
        
        #FFT 윈도우 선택 옵션
        self.window_type = tk.StringVar()
        self.window_type.set("Rectangular")

        tk.Label(master, text="FFT Window").grid(row=2, column=1, padx=10)
        self.opt_window = tk.OptionMenu(master, self.window_type, "Hann", "Hamming", "Rectangular")
        self.opt_window.grid(row=2, column=1, padx=10)

        # 필터 파라미터 입력 필드
        tk.Label(master, text="HPF Cutoff (Hz)").grid(row=4, column=0, padx=10, pady=5, sticky="w")
        self.hpf_cutoff_entry = tk.Entry(master)
        self.hpf_cutoff_entry.insert(0, "1")  # 기본값 설정
        self.hpf_cutoff_entry.grid(row=4, column=1, padx=10, pady=5, sticky="w")

        tk.Label(master, text="LPF Cutoff (Hz)").grid(row=5, column=0, padx=10, pady=5, sticky="w")
        self.lpf_cutoff_entry = tk.Entry(master)
        self.lpf_cutoff_entry.insert(0, "1000")  # 기본값 설정
        self.lpf_cutoff_entry.grid(row=5, column=1, padx=10, pady=5, sticky="w")

        tk.Label(master, text="Filter Order").grid(row=6, column=0, padx=10, pady=5, sticky="w")
        self.filter_order_entry = tk.Entry(master)
        self.filter_order_entry.insert(0, "4")  # 기본값 설정
        self.filter_order_entry.grid(row=6, column=1, padx=10, pady=5, sticky="w")
    # ---------- 파형 표시 공통 함수 ----------

    def show_waveform(self, signal, fs, title="Waveform + FFT"):
        N = len(signal)
        t = np.arange(N) / fs

        # --- FFT 계산 ---
        # 필요하면 윈도우 곱해도 됨 (여기서는 생략)
        wtype = self.window_type.get() if hasattr(self, "window_type") else "Rectangular"
        win = self.make_window(N, wtype)


        Nfft = next_pow2(N)          # 2의 거듭제곱으로 패딩 (원하면 N 으로 바꿔도 됨)
        X = np.fft.rfft(signal * win, Nfft)
        freqs = np.fft.rfftfreq(Nfft, d=1.0/fs)

        mag = 20 * np.log10(np.abs(X) + 1e-12)   # dB 스케일

        # --- Plotly 서브플롯 생성: 2행 1열 ---
        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=False,
            vertical_spacing=0.12,
            subplot_titles=("Time Domain Waveform", "FFT Magnitude")
        )

        # (1) 시간 파형
        fig.add_trace(
            go.Scatter(x=t, y=signal, mode="lines", name="Waveform"),
            row=1, col=1
        )

        # (2) FFT Magnitude
        fig.add_trace(
            go.Scatter(x=freqs, y=mag, mode="lines", name="FFT |X(f)| (dB)"),
            row=2, col=1
        )

        fig.update_xaxes(range=[0, 500], row=2, col=1)

        fig.update_xaxes(title_text="Time (s)", row=1, col=1)
        fig.update_yaxes(title_text="Amplitude", row=1, col=1)

        fig.update_xaxes(title_text="Frequency (Hz)", row=2, col=1)
        fig.update_yaxes(title_text="Magnitude (dB)", row=2, col=1)

        # 필요하면 로그 스케일 주파수로 보고 싶을 때:
        fig.update_xaxes(type="log", row=2, col=1)

        fig.update_layout(
            title=title,
            hovermode="x unified",
            height=850
        )

        fig.show()

    # ---------- 파일 로딩 + 파형 즉시 표시 ----------

    def make_window(self, N, wtype):
        if wtype == "Hann":
            return np.hanning(N)
        elif wtype == "Hamming":
            return np.hamming(N)
        elif wtype == "Rectangular":
            return np.ones(N)

    def load_input(self):
        path = filedialog.askopenfilename(
            title="입력 신호 WAV 선택",
            filetypes=[("WAV files", "*.wav"), ("All files", "*.*")]
        )
        if not path:
            return

        self.input_path = path
        self.lbl_input.config(text=os.path.basename(path))

        # 선택하자마자 파형 표시(입력)
        
        try:
            fs, sig = wavfile.read(self.input_path)
            if sig.ndim > 1:
                sig = sig[:, 0]
            self.show_waveform(sig, fs, title="입력 신호 Waveform")
        except Exception as e:
            messagebox.showerror("에러", f"입력 WAV를 읽는 중 에러 발생:\n{e}")
            


    def load_output(self):
        path = filedialog.askopenfilename(
            title="반응(출력) 신호 WAV 선택",
            filetypes=[("WAV files", "*.wav"), ("All files", "*.*")]
        )
        if not path:
            return

        self.output_path = path
        self.lbl_output.config(text=os.path.basename(path))

        # 선택하자마자 파형 표시(반응응)
        try:
            fs, sig = wavfile.read(self.output_path)
            if sig.ndim > 1:
                sig = sig[:, 0]
            self.show_waveform(sig, fs, title="반응 신호 Waveform")
        except Exception as e:
            messagebox.showerror("에러", f"반응 WAV를 읽는 중 에러 발생:\n{e}")

    # ---------- 메인 분석 ----------# 

    def analyze(self):

        if self.input_path is None or self.output_path is None:
            messagebox.showwarning("경고", "입력 WAV와 반응 WAV를 모두 선택하세요.")
            return

        try:
            fs_x, sig_x = wavfile.read(self.input_path)
            fs_y, sig_y = wavfile.read(self.output_path)
        except Exception as e:
            messagebox.showerror("에러", f"WAV 파일을 읽는 중 에러 발생:\n{e}")
            return

        if fs_x != fs_y:
            messagebox.showerror(
                "에러",
                f"샘플레이트가 다릅니다.\n입력: {fs_x} Hz, 반응: {fs_y} Hz"
            )
            return

        fs = fs_x

        # 스테레오면 한 채널만 사용
        if sig_x.ndim > 1:
            sig_x = sig_x[:, 0]
        if sig_y.ndim > 1:
            sig_y = sig_y[:, 0]

        # 길이 맞추기
        N = min(len(sig_x), len(sig_y))
        sig_x = sig_x[:N].astype(float)
        sig_y = sig_y[:N].astype(float)

        # DC 제거 (HPF 전에 먼저 적용)
        x = sig_x - np.mean(sig_x)
        y = sig_y - np.mean(sig_y)

        # 필터링 파라미터 가져오기
        try:
            hpf_cutoff = float(self.hpf_cutoff_entry.get())
            lpf_cutoff = float(self.lpf_cutoff_entry.get())
            filter_order = int(self.filter_order_entry.get())
        except ValueError:
            messagebox.showerror("에러", "필터 파라미터를 올바른 숫자 형식으로 입력하세요.")
            return

        # 반응 신호에 HPF 적용 (DC 제거)
        y_filtered = butter_hpf(y, hpf_cutoff, fs, filter_order)
        # 반응 신호에 LPF 적용 (고주파 노이즈 제거)
        y_filtered = butter_lpf(y_filtered, lpf_cutoff, fs, filter_order)
        
        # 필터링된 신호로 FRF 및 Cross-correlation 계산
        y = y_filtered

        if self.var_invert.get():
            y = -y

        # FFT 기반 cross-correlation
        corr = fft_xcorr(y, x)
        lags = np.arange(-N + 1, N)

        # Normalized Cross-Correlation
        denom = np.sqrt(np.sum(x**2) * np.sum(y**2)) + 1e-12
        ncc = corr / denom

        # 최대값 위치 = delay (samples)
        best_idx = int(np.argmax(ncc))
        best_lag = int(lags[best_idx])
        delay_sec = best_lag / fs
        delay_ms = delay_sec * 1000
        if fs == 8000:
            q = best_lag
        elif fs == 48000:
            q = best_lag //6
        else:
            self.txt_result.insert(tk.END, "지원하지 않는 샘플레이트입니다.\n")
            self.txt_result.insert(tk.END, "샘플레이트는 8k 또는 48k여야합니다\n")
        hex_q = hex(q)
        # FRF 계산
        freqs, mag, phase = compute_frf(x, y, fs)

        # 결과 텍스트 출력
        self.txt_result.delete("1.0", tk.END)
        self.txt_result.insert(tk.END, "===== Normalized Cross-Correlation 기반 Delay =====\n")
        self.txt_result.insert(tk.END, f"샘플레이트: {fs} Hz\n")
        self.txt_result.insert(tk.END, f"지연 (샘플): {best_lag} samples\n")
        self.txt_result.insert(tk.END, f"지연 (16진수 변환값) : {hex_q} \n")
        self.txt_result.insert(tk.END, f"지연 (초): {delay_sec:.6f} s\n")
        self.txt_result.insert(tk.END, f"지연 (ms): {delay_ms:.3f} ms\n")
        self.txt_result.insert(tk.END, "\n※ lag > 0 이면 '반응 신호가 입력보다 늦게 도달'했다는 의미입니다.\n")

        # Plotly 그래프 표시
        self.show_plots(lags, ncc, best_lag, x, y, fs, freqs, mag, phase, delay_ms)

    # ---------- Plotly 그래프들 ----------

    def show_plots(self, lags, ncc, best_lag, x, y, fs, freqs, mag, phase, delay_ms):
        # 1) Normalized Cross-Correlation
        fig_corr = go.Figure()
        fig_corr.add_trace(go.Scatter(x=lags, y=ncc, mode="lines", name="NCC"))
        fig_corr.add_vline(
            x=best_lag,
            line_dash="dash",
            annotation_text=f"max @ {best_lag} samples",
            annotation_position="top left"
        )
        fig_corr.update_layout(
            title="Normalized Cross-Correlation",
            xaxis_title="Lag (samples)",
            yaxis_title="NCC",
            hovermode="x unified"
        )
        fig_corr.show()

        # 2) 정렬된 신호
        N = len(x)
        t = np.arange(N) / fs
        shifted_t = (np.arange(N) - best_lag) / fs

        # 서브플롯: 위 = 정렬된 신호, 아래 = 원본 반응
        fig_align = make_subplots(
            rows=2, cols=1,
            shared_xaxes=False,
            vertical_spacing=0.12,
            subplot_titles=(
                f"Signal Alignment (delay ≈ {delay_ms:.2f} ms)",
                "반응 신호 원본 (y[n])"
            )
        )

        # (row 1) 입력 + shift된 반응
        fig_align.add_trace(
            go.Scatter(x=t, y=x, mode="lines", name="입력 x[n]"),
            row=1, col=1
        )
        fig_align.add_trace(
            go.Scatter(x=shifted_t, y=y, mode="lines", name="반응 y[n] (shifted)"),
            row=1, col=1
        )

        # (row 2) 원본 반응 y[n] (shift 적용 안한 것)
        fig_align.add_trace(
            go.Scatter(x=t, y=y, mode="lines", name="반응 y[n] (원본)"),
            row=2, col=1
        )

        # 축 라벨 설정
        fig_align.update_xaxes(title_text="Time (s)", row=1, col=1)
        fig_align.update_yaxes(title_text="Amplitude", row=1, col=1)

        fig_align.update_xaxes(title_text="Time (s)", row=2, col=1)
        fig_align.update_yaxes(title_text="Amplitude", row=2, col=1)

        fig_align.update_layout(
            hovermode="x unified",
            height=800  # 필요하면 더 키워도 됨
        )

        fig_align.show()

        # 3) FRF Magnitude
        fig_mag = go.Figure()
        fig_mag.add_trace(go.Scatter(x=freqs, y=mag, mode="lines", name="|H(f)| (dB)"))
        fig_mag.update_layout(
            title="FRF Magnitude",
            xaxis_title="Frequency (Hz)",
            yaxis_title="Magnitude (dB)",
            xaxis_type="log",
            hovermode="x unified"
        )
        fig_mag.show()

        # 4) FRF Phase
        fig_phase = go.Figure()
        fig_phase.add_trace(go.Scatter(x=freqs, y=phase, mode="lines", name="∠H(f) (rad)"))
        fig_phase.update_layout(
            title="FRF Phase",
            xaxis_title="Frequency (Hz)",
            yaxis_title="Phase (rad)",
            xaxis_type="log",
            hovermode="x unified"
        )
        fig_phase.show()

# ---------- 메인 실행부 ----------

if __name__ == "__main__":
    root = tk.Tk()
    app = DelayAnalyzerApp(root)
    root.mainloop()
