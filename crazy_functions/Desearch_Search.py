import os
from html import escape
from urllib.parse import urlsplit

import requests

from toolbox import CatchException, update_ui


SEARCH_URL = "https://api.desearch.ai/search"
MAX_QUERY_LENGTH = 2000


def _is_source_url(url):
    if any(char.isspace() or ord(char) < 32 or char in ("\x7f", "\\") for char in url):
        return False
    try:
        url.encode("utf-8")
        parts = urlsplit(url)
        port = parts.port
        return (
            parts.scheme in ("http", "https")
            and bool(parts.hostname)
            and parts.username is None
            and (port is None or port > 0)
        )
    except ValueError:
        return False


def _escape_text(text, api_key):
    # 避免聊天渲染器把搜索结果中的反引号识别为代码块。
    text = text.replace(api_key, "[已隐藏]").encode("utf-8", errors="replace").decode("utf-8")
    return escape(text).replace("`", "&#96;")


def _format_results(payload, api_key):
    results = payload.get("results") if isinstance(payload, dict) else None
    invalid_response = "Desearch 返回了无法解析的搜索结果。"
    if not isinstance(results, list):
        return invalid_response
    if not results:
        return "没有找到匹配的网页。"

    entries = []
    for result in results:
        if not isinstance(result, dict):
            continue
        url = result.get("url")
        if not isinstance(url, str) or api_key in url or not _is_source_url(url):
            continue
        title = result.get("title")
        if not isinstance(title, str) or not title.strip():
            title = url
        link = (
            f'<a href="{_escape_text(url, api_key)}" target="_blank" rel="noopener noreferrer">'
            f'{_escape_text(title, api_key)}</a>'
        )
        highlights = result.get("highlights")
        passages = ""
        if isinstance(highlights, list):
            passages = "".join(
                f"<p>{_escape_text(text, api_key)}</p>"
                for text in highlights
                if isinstance(text, str) and text.strip()
            )
        entries.append(f"<li>{link}{passages}</li>")

    if not entries:
        return invalid_response
    return '<div class="markdown-body"><ol>' + "".join(entries) + "</ol></div>"


def _search(query, api_key):
    try:
        with requests.Session() as session:
            # 防止 requests 使用 .netrc 中的凭据覆盖用户配置的密钥。
            session.trust_env = False
            response = session.post(
                SEARCH_URL,
                json={"query": query, "highlights": True},
                headers={"Authorization": api_key},
                timeout=(5, 25),
                allow_redirects=False,
            )
        status = response.status_code
        if 300 <= status < 400:
            return "Desearch 搜索请求遇到重定向，已停止。"
        if status in (401, 403):
            return "Desearch 拒绝访问，请检查 API 密钥。"
        if status == 429:
            return "Desearch 搜索请求过于频繁，请稍后再试。"
        if status != 200:
            return "Desearch 搜索请求失败，请稍后再试。"
        return _format_results(response.json(), api_key)
    except requests.Timeout:
        return "Desearch 搜索超时，请稍后再试。"
    except requests.exceptions.JSONDecodeError:
        return "Desearch 返回了无法解析的搜索结果。"
    except (requests.RequestException, ValueError):
        return "无法完成 Desearch 搜索请求，请检查网络和 API 密钥。"


@CatchException
def Desearch网页搜索(txt, llm_kwargs, plugin_kwargs, chatbot, history, system_prompt, user_request):
    label = "Desearch 网页搜索"
    query = txt.strip()
    api_key = os.environ.get("DESEARCH_API_KEY", "").strip()
    if not query:
        chatbot.append((label, "请先在输入区输入搜索关键词或问题。"))
    elif len(query) > MAX_QUERY_LENGTH:
        chatbot.append((label, f"搜索内容不能超过 {MAX_QUERY_LENGTH} 个字符，请缩短后再试。"))
    elif not api_key:
        chatbot.append((label, "请在启动程序前设置环境变量 DESEARCH_API_KEY。"))
    else:
        chatbot.append((label, "正在搜索网页……"))
        yield from update_ui(chatbot=chatbot, history=history)
        chatbot[-1] = (label, _search(query, api_key))
    yield from update_ui(chatbot=chatbot, history=history)
