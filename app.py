from __future__ import annotations
import gc, json, os
from pathlib import Path

os.environ.setdefault("OMP_THREAD_LIMIT", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import gradio as gr
import pandas as pd
from analyzer import analyze_match, empty_ah, empty_history, empty_one_x_two, empty_ou
from ocr_engine import extract_session

def scan_images(files, progress=gr.Progress()):
    defaults = (empty_one_x_two(), empty_ah(), empty_ou(), empty_history())
    if not files:
        return (*defaults, "사진을 먼저 올려주세요.")
    paths = [x if isinstance(x, str) else getattr(x, "name", "") for x in files[:10]]
    paths = [x for x in paths if x]
    try:
        result = extract_session(paths, progress)
        c = result["counts"]
        return (
            result["one_x_two"], result["ah"], result["ou"], result["history"],
            f"완료: 1X2 {c['one_x_two']}, AH {c['ah']}, O/U {c['ou']}, 변동 {c['history']}. 숫자를 확인하세요."
        )
    except Exception as exc:
        return (*defaults, f"OCR 오류: {type(exc).__name__}: {exc}")
    finally:
        gc.collect()

def run_analysis(match_name, sport, bankroll, max_stake, one, ah, ou, history):
    try:
        report, table, data = analyze_match(
            str(match_name or ""), str(sport or "soccer"),
            float(bankroll or 100000), float(max_stake or 3),
            pd.DataFrame(one), pd.DataFrame(ah), pd.DataFrame(ou), pd.DataFrame(history)
        )
        out = Path("/tmp/odds_ai"); out.mkdir(exist_ok=True)
        jp, cp = out/"report.json", out/"markets.csv"
        jp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        table.to_csv(cp, index=False, encoding="utf-8-sig")
        return report, table, str(jp), str(cp)
    except Exception as exc:
        return f"## 분석 오류\n{type(exc).__name__}: {exc}", pd.DataFrame(), None, None
    finally:
        gc.collect()

with gr.Blocks(title="Odds AI Pro Lite") as demo:
    gr.Markdown("# Odds AI Pro — Render Lite\n무료 Render의 512MB 메모리에 맞춘 저메모리 버전입니다.")
    with gr.Row():
        match = gr.Textbox(label="경기명")
        sport = gr.Dropdown(["soccer","baseball","basketball","volleyball","icehockey"], value="soccer", label="종목")
        bankroll = gr.Number(value=100000, label="기준 자금")
        max_stake = gr.Number(value=3, label="최대 배팅 %")
    files = gr.File(label="캡처 최대 10장", file_count="multiple", file_types=["image"], type="filepath")
    gr.Markdown("처음에는 2장으로 시험하고, 정상 작동하면 5장→10장으로 늘리세요.")
    scan = gr.Button("캡처 자동 추출", variant="primary")
    status = gr.Markdown()
    with gr.Tabs():
        with gr.Tab("1X2"):
            one = gr.Dataframe(value=empty_one_x_two(), headers=["구분","홈","무","원정"], interactive=True)
        with gr.Tab("아시안 핸디캡"):
            ah = gr.Dataframe(value=empty_ah(), headers=["라인","홈","원정","Pin 홈","Pin 원정","Avg 홈","Avg 원정","초기 홈"], interactive=True)
        with gr.Tab("오버/언더"):
            ou = gr.Dataframe(value=empty_ou(), headers=["기준점","Over","Under","Pin O","Pin U","Avg O","Avg U"], interactive=True)
        with gr.Tab("변동 이력"):
            history = gr.Dataframe(value=empty_history(), headers=["시간","방향","배당","변화량"], interactive=True)
    analyze = gr.Button("AI 종합 리포트 생성", variant="primary")
    report = gr.Markdown()
    table = gr.Dataframe(label="시장별 평가", interactive=False)
    with gr.Row():
        jf = gr.File(label="JSON")
        cf = gr.File(label="CSV")

    scan.click(scan_images, files, [one, ah, ou, history, status], concurrency_limit=1, concurrency_id="ocr")
    analyze.click(run_analysis, [match,sport,bankroll,max_stake,one,ah,ou,history], [report,table,jf,cf], concurrency_limit=1)

demo.queue(default_concurrency_limit=1, max_size=2)

if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=int(os.getenv("PORT", "10000")),
        show_error=True,
        max_file_size="15mb",
    )
