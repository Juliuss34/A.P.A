from __future__ import annotations
import json
from typing import Any, Callable, Dict, List
from apa_core.tools.local_rag import index_workspace, search_local_rag
from apa_core.tools.memory_consolidation import compact_history, compile_workspace
from apa_core.tools.report_manager import create_report, list_reports, read_report
from apa_core.tools.routine_digest import run_routine_digest
from apa_core.tools.web_fetch import web_fetch
from apa_core.tools.web_search import web_search

def _tool_web_search(a: Dict[str, Any]) -> str: return json.dumps(web_search(str(a.get("query") or ""), int(a.get("max_results") or 5)), ensure_ascii=False)
def _tool_web_fetch(a: Dict[str, Any]) -> str: return json.dumps(web_fetch(str(a.get("url") or ""), int(a.get("max_chars") or 2500)), ensure_ascii=False)
def _tool_create_report(a: Dict[str, Any]) -> str: return json.dumps(create_report(str(a.get("title") or "Rapport A.P.A"), str(a.get("summary") or ""), a.get("findings") if isinstance(a.get("findings"), list) else None, a.get("sources") if isinstance(a.get("sources"), list) else None, a.get("limitations") if isinstance(a.get("limitations"), list) else None, a.get("tags") if isinstance(a.get("tags"), list) else None), ensure_ascii=False)
def _tool_list_reports(a: Dict[str, Any]) -> str: return json.dumps(list_reports(str(a.get("query") or ""), int(a.get("limit") or 20)), ensure_ascii=False)
def _tool_read_report(a: Dict[str, Any]) -> str: return json.dumps(read_report(str(a.get("file_or_id") or "")), ensure_ascii=False)
def _tool_rag_index(_: Dict[str, Any]) -> str: return json.dumps(index_workspace(), ensure_ascii=False)
def _tool_rag_search(a: Dict[str, Any]) -> str: return json.dumps(search_local_rag(str(a.get("query") or ""), int(a.get("limit") or 5)), ensure_ascii=False)
def _tool_routine_digest(_: Dict[str, Any]) -> str: return json.dumps(run_routine_digest(), ensure_ascii=False)
def _tool_compact_memory(a: Dict[str, Any]) -> str: return json.dumps(compact_history(int(a.get("keep_recent") or 10)), ensure_ascii=False)
def _tool_compile_workspace(_: Dict[str, Any]) -> str: return json.dumps(compile_workspace(), ensure_ascii=False)

V46_TOOLS: List[Dict[str, Any]] = [
    {"type": "function", "function": {"name": "web_search", "description": "Recherche web multi-moteurs.", "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "max_results": {"type": "integer", "default": 5}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "web_fetch", "description": "Extrait le texte d une page HTML/texte (anti-binaire).", "parameters": {"type": "object", "properties": {"url": {"type": "string"}, "max_chars": {"type": "integer", "default": 2500}}, "required": ["url"]}}},
    {"type": "function", "function": {"name": "create_report", "description": "Cree un rapport Markdown traceable avec SHA-256.", "parameters": {"type": "object", "properties": {"title": {"type": "string"}, "summary": {"type": "string"}, "findings": {"type": "array", "items": {"type": "string"}}, "sources": {"type": "array", "items": {"type": "object"}}, "limitations": {"type": "array", "items": {"type": "string"}}, "tags": {"type": "array", "items": {"type": "string"}}}, "required": ["title", "summary"]}}},
    {"type": "function", "function": {"name": "list_reports", "description": "Liste les rapports indexes.", "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "default": 20}}, "required": []}}},
    {"type": "function", "function": {"name": "read_report", "description": "Lit un rapport et verifie son SHA-256.", "parameters": {"type": "object", "properties": {"file_or_id": {"type": "string"}}, "required": ["file_or_id"]}}},
    {"type": "function", "function": {"name": "rag_index", "description": "Indexe notes, rapports et etat local.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "rag_search", "description": "Recherche dans le RAG local.", "parameters": {"type": "object", "properties": {"query": {"type": "string"}, "limit": {"type": "integer", "default": 5}}, "required": ["query"]}}},
    {"type": "function", "function": {"name": "routine_digest", "description": "Execute la routine de veille locale.", "parameters": {"type": "object", "properties": {}, "required": []}}},
    {"type": "function", "function": {"name": "compact_memory", "description": "Archive l historique et consolide la memoire episodique.", "parameters": {"type": "object", "properties": {"keep_recent": {"type": "integer", "default": 10}}, "required": []}}},
    {"type": "function", "function": {"name": "compile_workspace", "description": "Compile apa_core et les scripts agent.", "parameters": {"type": "object", "properties": {}, "required": []}}},
]
V46_DISPATCH: Dict[str, Callable[[Dict[str, Any]], str]] = {
    "web_search": _tool_web_search, "web_fetch": _tool_web_fetch, "create_report": _tool_create_report,
    "list_reports": _tool_list_reports, "read_report": _tool_read_report, "rag_index": _tool_rag_index,
    "rag_search": _tool_rag_search, "routine_digest": _tool_routine_digest, "compact_memory": _tool_compact_memory,
    "compile_workspace": _tool_compile_workspace,
}