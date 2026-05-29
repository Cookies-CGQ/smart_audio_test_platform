from __future__ import annotations

from datetime import datetime
from pathlib import Path
from html import escape

from sqlalchemy.orm import Session

from ..config import REPORT_DIR
from ..models import TestCaseResult, TestRun


def generate_reports(db: Session, run_id: int) -> tuple[str, str]:
    run = db.get(TestRun, run_id)
    if not run:
        raise ValueError("测试记录不存在")
    results = db.query(TestCaseResult).filter(TestCaseResult.run_id == run_id).order_by(TestCaseResult.id.asc()).all()
    out_dir = Path(run.data_dir or REPORT_DIR / f"run_{run_id}")
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / "report.html"
    xlsx_path = out_dir / "report.xlsx"
    html_path.write_text(_render_html(run, results), encoding="utf-8")
    _render_xlsx(run, results, xlsx_path)
    return str(html_path), str(xlsx_path)


def _render_html(run: TestRun, results: list[TestCaseResult]) -> str:
    pass_count = sum(1 for item in results if item.result == "PASS")
    fail_count = sum(1 for item in results if item.result == "FAIL")
    review_count = sum(1 for item in results if item.result == "NEED_REVIEW")
    rows = "\n".join(
        f"""
        <tr>
          <td>{escape(item.case_name)}</td>
          <td>{escape(item.audio_file or '-')}</td>
          <td>{escape(item.distance or '-')}</td>
          <td>{escape(item.angle or '-')}</td>
          <td>{escape(item.judge_mode)}</td>
          <td>{escape(item.expected_keywords or '-')}</td>
          <td class="result {escape(item.result.lower())}">{escape(item.result)}</td>
          <td>{escape(_kws_summary(item))}</td>
          <td>{escape(item.fail_reason or item.matched_log or '-')}</td>
          <td>{escape(item.confirmed_by or '-')}</td>
          <td>{escape(item.confirmed_at.strftime('%Y-%m-%d %H:%M:%S') if item.confirmed_at else '-')}</td>
        </tr>
        """
        for item in results
    )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>测试报告 #{run.id}</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei', sans-serif; color:#172033; margin:32px; background:#f7f9fd; }}
.card {{ background:white; border:1px solid #e5eafa; border-radius:20px; padding:24px; box-shadow:0 20px 60px rgba(24,39,75,.08); margin-bottom:18px; }}
h1 {{ margin:0 0 8px; }}
.meta {{ display:grid; grid-template-columns: repeat(3, 1fr); gap:12px; }}
.meta div {{ background:#f7f9fd; border-radius:14px; padding:12px; }}
.meta span {{ color:#667085; display:block; font-size:12px; margin-bottom:4px; }}
table {{ width:100%; border-collapse:collapse; background:white; overflow:hidden; border-radius:16px; }}
th, td {{ text-align:left; padding:12px; border-bottom:1px solid #eef2f7; font-size:14px; }}
th {{ color:#667085; background:#f7f9fd; }}
.result {{ font-weight:800; }} .pass {{ color:#168a68; }} .fail {{ color:#d04444; }} .need_review {{ color:#a46b00; }}
</style>
</head>
<body>
<div class="card">
  <h1>智能硬件音频功能测试报告</h1>
  <p>生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
  <div class="meta">
    <div><span>SN</span>{escape(run.sn)}</div>
    <div><span>测试人员</span>{escape(run.operator)}</div>
    <div><span>总结果</span>{escape(run.overall_result)}</div>
    <div><span>距离</span>{escape(run.default_distance or '-')}</div>
    <div><span>角度</span>{escape(run.default_angle or '-')}</div>
    <div><span>日志来源</span>{escape(run.log_source or 'serial')}</div>
    <div><span>串口</span>{escape(run.serial_port or '-')} @ {escape(str(run.baudrate or '-'))}</div>
    <div><span>导入日志</span>{escape(run.imported_log_file or '-')}</div>
  </div>
</div>
<div class="card">
  <h2>结果汇总</h2>
  <p>总用例：{len(results)}，PASS：{pass_count}，FAIL：{fail_count}，NEED_REVIEW：{review_count}</p>
</div>
<div class="card">
  <h2>用例明细</h2>
  <table>
    <thead><tr><th>用例</th><th>音频</th><th>距离</th><th>角度</th><th>判定方式</th><th>期望关键字</th><th>结果</th><th>KWS 统计</th><th>说明</th><th>确认人</th><th>确认时间</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>
</body>
</html>"""


def _render_xlsx(run: TestRun, results: list[TestCaseResult], path: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = Workbook()
    ws = wb.active
    ws.title = "测试报告"
    ws.append(["智能硬件音频功能测试报告"])
    ws.append(["Run ID", run.id, "SN", run.sn, "总结果", run.overall_result])
    ws.append(["测试人员", run.operator, "距离", run.default_distance, "角度", run.default_angle])
    ws.append([])
    headers = ["用例", "音频", "距离", "角度", "判定方式", "期望关键字", "失败关键字", "结果", "KWS统计", "失败原因", "匹配日志", "确认人", "确认时间", "串口日志", "录音文件"]
    ws.append(headers)
    for cell in ws[5]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="EEF2FF")
        cell.alignment = Alignment(horizontal="center")
    for item in results:
        ws.append([
            item.case_name,
            item.audio_file,
            item.distance,
            item.angle,
            item.judge_mode,
            item.expected_keywords,
            item.fail_keywords,
            item.result,
            _kws_summary(item),
            item.fail_reason,
            item.matched_log,
            item.confirmed_by,
            item.confirmed_at.strftime("%Y-%m-%d %H:%M:%S") if item.confirmed_at else None,
            item.serial_log_file,
            item.record_file,
        ])
    from openpyxl.utils import get_column_letter

    widths = [26, 28, 12, 12, 16, 24, 24, 14, 24, 32, 32, 16, 22, 34, 34]
    for idx, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(idx)].width = width
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def _kws_summary(item: TestCaseResult) -> str:
    if item.judge_mode != "kws_rate" or not item.trial_count:
        return "-"
    latency_text = ""
    if item.avg_latency_ms is not None:
        latency_text = f"，平均时延 {item.avg_latency_ms:.2f} ms，P95 {item.p95_latency_ms:.2f} ms"
    if getattr(item, "kws_expectation", "wake") == "no_wake":
        false_accept_rate = f"{item.false_accept_rate:.2f}%" if item.false_accept_rate is not None else "-"
        return f"{false_accept_rate}（误唤醒 {item.false_accept_count or 0}/{item.trial_count}{latency_text}）"
    wake_rate = f"{item.wake_rate:.2f}%" if item.wake_rate is not None else "-"
    timeout_text = f"，超时 {item.timeout_count}" if item.timeout_count else ""
    return f"{wake_rate}（成功 {item.success_count or 0}/{item.trial_count}{timeout_text}{latency_text}）"
