from __future__ import annotations

import re
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable


@dataclass
class JudgeResult:
    result: str
    reason: str | None = None
    matched_log: str | None = None
    confirmed_by: str | None = None
    confirmed_at: datetime | None = None


@dataclass
class TrialJudgeResult:
    result: str
    reason: str | None = None
    matched_log: str | None = None


def parse_keywords(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in re.split(r"[,;，；\n]+", value) if item.strip()]


def _match_one(text: str, keyword: str, use_regex: bool) -> bool:
    if not keyword:
        return False
    if use_regex:
        try:
            return re.search(keyword, text, re.MULTILINE) is not None
        except re.error:
            return keyword in text
    return keyword in text


def match_keywords(text: str, keywords: list[str], rule: str) -> tuple[bool, str | None]:
    if not keywords:
        return False, None
    use_regex = rule == "regex"
    if rule == "all":
        ok = all(_match_one(text, keyword, False) for keyword in keywords)
        return ok, " / ".join(keywords) if ok else None
    if rule in {"any", "contains", "regex"}:
        for keyword in keywords:
            if _match_one(text, keyword, use_regex):
                return True, keyword
        return False, None
    for keyword in keywords:
        if keyword in text:
            return True, keyword
    return False, None


def judge_serial_keyword(
    get_log_text: Callable[[], str],
    expected_keywords: str | None,
    fail_keywords: str | None,
    match_rule: str,
    timeout_sec: float,
    stop_requested: Callable[[], bool] | None = None,
    pause_requested: Callable[[], bool] | None = None,
) -> JudgeResult:
    expected = parse_keywords(expected_keywords)
    failed = parse_keywords(fail_keywords)
    deadline = time.monotonic() + max(timeout_sec, 0)

    while True:
        if stop_requested and stop_requested():
            return JudgeResult("ABORT", "测试被停止", None)

        # Pause should not consume the keyword timeout budget. During pause the
        # serial reader can keep collecting logs, but judgment time is extended.
        if pause_requested and pause_requested():
            pause_start = time.monotonic()
            while pause_requested() and not (stop_requested and stop_requested()):
                time.sleep(0.1)
            deadline += time.monotonic() - pause_start
            continue

        text = get_log_text()
        fail_ok, fail_keyword = match_keywords(text, failed, "any")
        if fail_ok:
            return JudgeResult("FAIL", f"匹配到失败关键字：{fail_keyword}", fail_keyword)

        pass_ok, pass_keyword = match_keywords(text, expected, match_rule)
        if pass_ok:
            return JudgeResult("PASS", f"匹配到期望关键字：{pass_keyword}", pass_keyword)

        if time.monotonic() >= deadline:
            return JudgeResult("FAIL", f"等待 {timeout_sec}s 超时，未匹配到期望关键字", None)

        time.sleep(0.1)


def judge_serial_keyword_once(
    get_log_text: Callable[[], str],
    expected_keywords: str | None,
    fail_keywords: str | None,
    match_rule: str,
    timeout_sec: float,
    stop_requested: Callable[[], bool] | None = None,
    pause_requested: Callable[[], bool] | None = None,
) -> TrialJudgeResult:
    expected = parse_keywords(expected_keywords)
    failed = parse_keywords(fail_keywords)
    deadline = time.monotonic() + max(timeout_sec, 0)

    while True:
        if stop_requested and stop_requested():
            return TrialJudgeResult("ABORT", "测试被停止", None)

        if pause_requested and pause_requested():
            pause_start = time.monotonic()
            while pause_requested() and not (stop_requested and stop_requested()):
                time.sleep(0.1)
            deadline += time.monotonic() - pause_start
            continue

        text = get_log_text()
        fail_ok, fail_keyword = match_keywords(text, failed, "any")
        if fail_ok:
            return TrialJudgeResult("FAIL", f"匹配到失败关键字：{fail_keyword}", fail_keyword)

        pass_ok, pass_keyword = match_keywords(text, expected, match_rule)
        if pass_ok:
            return TrialJudgeResult("PASS", f"匹配到期望关键字：{pass_keyword}", pass_keyword)

        if time.monotonic() >= deadline:
            return TrialJudgeResult("TIMEOUT", f"等待 {timeout_sec}s 超时，未匹配到期望关键字", None)

        time.sleep(0.1)
