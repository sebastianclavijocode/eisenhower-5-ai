"""Eisenhower 5 + IA — tareas masivas, etiquetas, Kanban y completadas."""
from __future__ import annotations

import hashlib
import html
import json
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

import requests
import streamlit as st

from task_parser import ZONES, extract_tasks, new_task, normalize_import, parse_tags, proposed_subtasks

try:
    from streamlit_dnd import dnd, apply_move
except ImportError:
    dnd = None
    apply_move = None

st.set_page_config(
    page_title="Eisenhower 5 + IA",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="collapsed",
)

ACTIVE_ZONES = list(ZONES)
MATRIX_ZONES = list(ZONES[1:])
DONE = "Completadas"
ALL_ZONES = ACTIVE_ZONES + [DONE]
ZONE_KEYS = {
    "Sin clasificar": "zone_inbox",
    "Do Now": "zone_now",
    "Schedule": "zone_schedule",
    "Delegate to Human": "zone_human",
    "Delegate to AI": "zone_ai",
    "Eliminate": "zone_eliminate",
}
META = {
    "Do Now": ("⚡", "Urgente · Importante", "#F5B9BF"),
    "Schedule": ("📅", "Importante · No urgente", "#BFE7F5"),
    "Delegate to Human": ("👥", "Asignar a una persona", "#F9E6A3"),
    "Delegate to AI": ("🤖", "Asignar a IA / automatización", "#D9CAFF"),
    "Eliminate": ("🗑️", "Eliminar o reducir", "#E9EAED"),
}

EXAMPLE = """Automatizaciones e inteligencia artificial
Schedule
- Corregir el formato de los números telefónicos para que las llamadas automatizadas lleguen correctamente.
- Ajustar los flujos del webinar: enlaces de pago después de la grabación, recordatorios 10 minutos antes y mensajes de seguimiento.
- Programar la sección de rutas de carreras y el carrusel dinámico.

Do Now
- Generar el reporte financiero mensual con videos ganadores, fuentes de matrículas y presupuesto publicitario.
- Crear y configurar en Stripe el enlace de pago de $500 MXN para la evaluación.
- Actualizar el presupuesto de remarketing y estimar las metas de alcance y gasto.
- Cambiar a amarillo los botones de la página de aterrizaje.
- Realizar pruebas de validación de videos y landing page.

No importante
- Adquirir y configurar técnicamente la cuenta de Zoom, coordinando la compra con Miriam.
- Indicar a Diana que organice los videos por mes, promoción y carrera.
- Localizar el video anterior de maestros y evaluar su reutilización."""

CSS = """
<style>
  :root { --board:#303B60; --muted:#dce5fb; }
  .block-container { max-width:1530px; padding-top:1.2rem; padding-bottom:2rem; }
  .eai-intro { display:flex; align-items:center; gap:10px; margin-bottom:5px; }
  .eai-intro strong { font-size:27px; letter-spacing:-.5px; }
  .eai-lead { opacity:.78; font-size:14px; margin-bottom:10px; }
  .st-key-matrix_shell {background:var(--board);padding:18px 18px 20px;border-radius:21px;box-shadow:0 14px 30px #0002;}
  .st-key-matrix_shell .st-key-zone_now,
  .st-key-matrix_shell .st-key-zone_schedule,
  .st-key-matrix_shell .st-key-zone_human,
  .st-key-matrix_shell .st-key-zone_ai,
  .st-key-matrix_shell .st-key-zone_eliminate {
    background:#ffffff10;border-radius:16px;border:1px solid #ffffff30;
    padding:12px 12px 10px;min-width:0;
  }
  .st-key-matrix_shell .eai-zone-head { font-size:17px; text-align:center; font-weight:800; color:white; }
  .st-key-matrix_shell .eai-zone-sub { font-size:11px; text-align:center; color:var(--muted); padding-bottom:9px; }
  .st-key-matrix_shell [class*='st-key-card_'],
  .st-key-zone_inbox [class*='st-key-card_'] {
    border-radius:14px!important;border:1px solid #00000012!important;
    padding:10px 11px 8px!important;margin-bottom:9px;
    box-shadow:0 7px 13px #07163127;
    color:#1a2635!important;
  }
  .st-key-matrix_shell .st-key-zone_now [class*='st-key-card_'] {background:#F5B9BF;}
  .st-key-matrix_shell .st-key-zone_schedule [class*='st-key-card_'] {background:#BFE7F5;}
  .st-key-matrix_shell .st-key-zone_human [class*='st-key-card_'] {background:#F9E6A3;}
  .st-key-matrix_shell .st-key-zone_ai [class*='st-key-card_'] {background:#D9CAFF;}
  .st-key-matrix_shell .st-key-zone_eliminate [class*='st-key-card_'] {background:#E9EAED;}
  .st-key-zone_inbox [class*='st-key-card_'] {background:#f5f4ef;}
  .eai-card-title{font-size:12.5px;line-height:1.38;font-weight:700;color:#243044;overflow-wrap:anywhere;}
  .eai-card-note{font-size:11px;color:#3c4655;margin:5px 0 3px;overflow-wrap:anywhere;}
  .eai-chips{display:flex;flex-wrap:wrap;gap:5px;margin-top:7px;}
  .eai-chip{display:inline-flex;align-items:center;border-radius:100px;background:#ffffffb0;color:#263045;font-size:10px;font-weight:700;padding:3px 8px;max-width:100%;overflow-wrap:anywhere;}
  .eai-zone-empty{font-size:12px;color:#dce3fa;text-align:center;border:1px dashed #ffffff50;border-radius:10px;padding:15px 6px;}
  .eai-zone-number{border-radius:20px;padding:2px 8px;background:#ffffff34;color:white;font-size:12px;margin-left:4px}
  .eai-mini {font-size:12px;color:#c1cae2;}
  .st-key-matrix_shell [class*='st-key-card_'] button,
  .st-key-zone_inbox [class*='st-key-card_'] button {font-size:11px!important;padding:3px 7px!important;min-height:28px!important;}
  .st-key-matrix_shell [class*='st-key-card_'] [data-testid='stHorizontalBlock'] {gap:5px;}
  .st-key-matrix_shell [class*='st-key-card_'] [data-testid='stVerticalBlock'] {gap:4px;}
  .st-key-zone_inbox [class*='st-key-card_'] [data-testid='stVerticalBlock']{gap:4px;}
  .eai-status{font-size:12px;opacity:.72;}
  .eai-help{font-size:12px;opacity:.75;margin-top:3px;}
  .eai-chip.owner{background:#1f2a44;color:#fff;}
  .eai-chip.proj{color:#fff;text-transform:none;font-weight:800;text-shadow:0 1px 1px #0003;}
  .eai-chip.noowner{background:#fff0;border:1px dashed #8a5a00;color:#6b4500;}
  .eai-chip.due{background:#ffffffd0;}
  .eai-chip.late{background:#c62828;color:#fff;}
  .eai-chip.fu{background:#ffffff80;}
  .eai-person{border:1px solid #00000014;border-radius:14px;padding:12px 14px;background:#f6f7fb;}
  .eai-person b{font-size:16px;}
  .eai-person .n{font-size:26px;font-weight:800;line-height:1.1;}
  .eai-person .s{font-size:12px;opacity:.75;}
  .eai-person .late{color:#c62828;font-weight:700;}
  .eai-fu{font-size:12px;border-left:3px solid #9aa7c7;padding:2px 0 2px 8px;margin:3px 0;opacity:.9;}
  .st-key-owner_quick label{display:none;}
  [class*='st-key-owner_'] [data-baseweb='select'] > div{min-height:30px;font-size:12px;}
</style>
"""
st.html(CSS)

# ---------- Guardado compartido en Supabase ----------
# Configura en Streamlit Cloud (Settings → Secrets):
#   SUPABASE_URL = "https://xxxx.supabase.co"
#   SUPABASE_KEY = "eyJ..."   (clave anon public)
# Sin esos secretos la app funciona como antes: solo durante la sesión.
def _secret(name: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(name, default) or default)
    except Exception:
        return default


SB_URL = _secret("SUPABASE_URL").rstrip("/")
SB_KEY = _secret("SUPABASE_KEY")
BOARD_ID = _secret("BOARD_ID", "principal")
CLOUD = bool(SB_URL and SB_KEY)


def _empty_board() -> dict:
    return {zone: [] for zone in ALL_ZONES}


def _normalize_board(raw) -> dict:
    board = _empty_board()
    if isinstance(raw, dict):
        for zone in ALL_ZONES:
            items = raw.get(zone)
            if isinstance(items, list):
                board[zone] = [t for t in items if isinstance(t, dict) and t.get("id")]
    return board


def _state_snapshot() -> dict:
    return {"board": st.session_state.board, "people": st.session_state.get("people", []),
            "projects": st.session_state.get("projects", [])}


def _fingerprint(_board=None) -> str:
    return hashlib.md5(json.dumps(_state_snapshot(), sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _normalize_projects(raw) -> list[dict]:
    out, seen = [], set()
    for p in raw if isinstance(raw, list) else []:
        if isinstance(p, dict) and str(p.get("name", "")).strip():
            name = str(p["name"]).strip()[:60]
            color = str(p.get("color") or "#6C63FF")
            if name not in seen and len(color) == 7 and color.startswith("#"):
                out.append({"name": name, "color": color})
                seen.add(name)
    return out


def _normalize_people(raw) -> list[str]:
    names = [str(n).strip()[:60] for n in raw if str(n).strip()] if isinstance(raw, list) else []
    return list(dict.fromkeys(names))


def _sb_headers() -> dict:
    return {"apikey": SB_KEY, "Authorization": f"Bearer {SB_KEY}", "Content-Type": "application/json"}


def cloud_pull() -> None:
    """Trae el tablero guardado si alguien lo cambió desde la última vez."""
    resp = requests.get(f"{SB_URL}/rest/v1/eisenhower", params={"id": f"eq.{BOARD_ID}", "select": "data"},
                        headers=_sb_headers(), timeout=8)
    resp.raise_for_status()
    rows = resp.json()
    if rows:
        data = rows[0].get("data") or {}
        version = int(data.get("version", 0))
        if version != st.session_state.get("cloud_version") or st.session_state.get("saved_fp") is None:
            st.session_state.board = _normalize_board(data.get("board"))
            st.session_state.people = _normalize_people(data.get("people"))
            st.session_state.projects = _normalize_projects(data.get("projects"))
            st.session_state.cloud_version = version
    else:
        st.session_state.cloud_version = 0
    st.session_state.saved_fp = _fingerprint(st.session_state.board)


def cloud_push() -> None:
    """Guarda el tablero completo como una sola fila."""
    version = int(st.session_state.get("cloud_version") or 0) + 1
    payload = {"id": BOARD_ID, "data": {**_state_snapshot(), "version": version},
               "updated_at": datetime.now(timezone.utc).isoformat()}
    resp = requests.post(f"{SB_URL}/rest/v1/eisenhower", json=payload, timeout=8,
                         headers={**_sb_headers(), "Prefer": "resolution=merge-duplicates,return=minimal"})
    resp.raise_for_status()
    st.session_state.cloud_version = version
    st.session_state.saved_fp = _fingerprint(st.session_state.board)


def cloud_sync(pull: bool = True) -> None:
    """Si hay cambios locales sin guardar los sube; si no, trae lo último de la nube."""
    if not CLOUD:
        return
    try:
        pending = (st.session_state.get("saved_fp") is not None
                   and _fingerprint(st.session_state.board) != st.session_state.saved_fp)
        if pending:
            cloud_push()
        elif pull:
            cloud_pull()
        st.session_state.cloud_error = ""
    except Exception as exc:  # la app sigue funcionando aunque la nube falle
        st.session_state.cloud_error = str(exc)


if "board" not in st.session_state:
    st.session_state.board = _empty_board()
if "people" not in st.session_state:
    st.session_state.people = []
if "projects" not in st.session_state:
    st.session_state.projects = []
cloud_sync()

# ---------- Responsables y seguimiento ----------
try:
    TZ = ZoneInfo(_secret("TZ", "America/Bogota"))
except Exception:
    TZ = timezone.utc
NO_OWNER = "— Sin responsable"
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def today() -> date:
    return datetime.now(TZ).date()


def now_str() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M")


def parse_due(value: str | None) -> date | None:
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def fmt_date(d: date) -> str:
    return f"{d.day} {MESES[d.month - 1]}"


def is_late(task: dict) -> bool:
    d = parse_due(task.get("due"))
    return bool(d and d < today() and not task.get("completed"))


def add_person(name: str) -> str:
    name = (name or "").strip()[:60]
    if name and name not in st.session_state.people:
        st.session_state.people.append(name)
    return name


def owner_options(current: str = "") -> list[str]:
    opts = [NO_OWNER] + list(st.session_state.people)
    if current and current not in opts:
        opts.append(current)
    return opts


def set_owner(task_id: str, owner: str) -> None:
    _, task = find_task(task_id)
    if task:
        task["owner"] = "" if owner == NO_OWNER else owner


NO_PROJECT = "— Sin proyecto"
NEW_PROJECT = "➕ Nuevo proyecto…"
PALETTE = ["#E4572E", "#2E86AB", "#17A398", "#F2A541", "#8E44AD", "#D7263D", "#3D5A80", "#6A994E", "#C9184A", "#5C6BC0"]


def project_names() -> list[str]:
    return [p["name"] for p in st.session_state.projects]


def project_color(name: str) -> str:
    for p in st.session_state.projects:
        if p["name"] == name:
            return p["color"]
    return "#7A8599"


def add_project(name: str, color: str | None = None) -> str:
    name = (name or "").strip()[:60]
    if name and name not in project_names():
        color = color or PALETTE[len(st.session_state.projects) % len(PALETTE)]
        st.session_state.projects.append({"name": name, "color": color})
    return name


def project_options(current: str = "", allow_new: bool = False) -> list[str]:
    opts = [NO_PROJECT] + project_names()
    if current and current not in opts:
        opts.append(current)
    return opts + ([NEW_PROJECT] if allow_new else [])


def project_chip(name: str) -> str:
    if not name:
        return ""
    return (f'<span class="eai-chip proj" style="background:{project_color(name)}">'
            f'{html.escape(name)}</span>')


def add_followup(task_id: str, text: str, new_due: date | None = None) -> None:
    _, task = find_task(task_id)
    if task and text.strip():
        task.setdefault("followups", []).append({"date": now_str(), "text": text.strip()})
        if new_due:
            task["due"] = new_due.isoformat()
if "bulk_input" not in st.session_state:
    st.session_state.bulk_input = ""
if "flash" not in st.session_state:
    st.session_state.flash = ""


def all_tasks() -> list[dict]:
    return [task for tasks in st.session_state.board.values() for task in tasks]


def find_task(task_id: str) -> tuple[str | None, dict | None]:
    for zone, items in st.session_state.board.items():
        for task in items:
            if task["id"] == task_id:
                return zone, task
    return None, None


def move_task(task_id: str, destination: str) -> None:
    if destination not in ALL_ZONES:
        return
    origin, task = find_task(task_id)
    if not task or origin is None or origin == destination:
        return
    st.session_state.board[origin].remove(task)
    if destination == DONE:
        task["last_zone"] = origin if origin != DONE else task.get("last_zone", "Sin clasificar")
        task["completed"] = True
        task["completed_at"] = now_str()
    else:
        task["completed"] = False
        task["completed_at"] = ""
        task["zone"] = destination
    st.session_state.board[destination].append(task)


def complete_task(task_id: str) -> None:
    move_task(task_id, DONE)


def restore_task(task_id: str) -> None:
    _, task = find_task(task_id)
    if task:
        move_task(task_id, task.get("last_zone", "Sin clasificar"))


def remove_task(task_id: str) -> None:
    zone, task = find_task(task_id)
    if zone and task:
        st.session_state.board[zone].remove(task)


def save_task(task_id: str, text: str, tags: str, note: str, destination: str,
              owner: str | None = None, due: date | None | str = "keep", project: str | None = None) -> None:
    _, task = find_task(task_id)
    if task and text.strip():
        task["text"] = text.strip()
        task["tags"] = parse_tags(tags)
        task["notes"] = note.strip()
        if owner is not None:
            task["owner"] = "" if owner == NO_OWNER else owner
        if project is not None:
            task["project"] = "" if project in (NO_PROJECT, NEW_PROJECT) else project
        if due != "keep":
            task["due"] = due.isoformat() if isinstance(due, date) else ""
        move_task(task_id, destination)


def fill_example() -> None:
    st.session_state.bulk_input = EXAMPLE


def add_bulk() -> None:
    text = st.session_state.get("bulk_input", "")
    split = st.session_state.get("bulk_split", False)
    extracted = extract_tasks(text, expand_lists=split)
    if not extracted:
        st.session_state.flash = "Pega al menos una tarea (una por línea o una lista con viñetas)."
        return
    choice = st.session_state.get("bulk_project", NO_PROJECT)
    if choice == NEW_PROJECT:
        project = add_project(st.session_state.get("bulk_new_project", ""))
        if not project:
            st.session_state.flash = "Escribe el nombre del proyecto nuevo."
            return
        st.session_state.bulk_project = project
        st.session_state.bulk_new_project = ""
    else:
        project = "" if choice == NO_PROJECT else choice
    existing = {t["text"].strip().casefold() for t in all_tasks()}
    added = 0
    for sentence in extracted:
        if sentence.strip().casefold() in existing:
            continue
        task = new_task(sentence, project=project)
        st.session_state.board["Sin clasificar"].append(task)
        existing.add(sentence.strip().casefold())
        added += 1
    st.session_state.bulk_input = ""  # en callback: seguro para el text_area
    st.session_state.flash = (f"Se agregaron {added} tareas nuevas a Sin clasificar"
                              + (f" en el proyecto {project}" if project else "") + ". Las repetidas se omitieron.")


def import_json() -> None:
    content = st.session_state.get("json_input", "")
    try:
        imported = normalize_import(json.loads(content))
    except (ValueError, json.JSONDecodeError) as exc:
        st.session_state.flash = f"No fue posible importar: {exc}"
        return
    st.session_state.board = {zone: [] for zone in ALL_ZONES}
    for task in imported:
        group = DONE if task.get("completed", False) else task["zone"]
        st.session_state.board[group].append(task)
    st.session_state.flash = f"Se recuperaron {len(imported)} tareas."


SIN_PROYECTO = "Sin proyecto"


def visible(task: dict) -> bool:
    chosen = st.session_state.get("proj_filter") or []
    return not chosen or (task.get("project") or SIN_PROYECTO) in chosen


def render_card(task: dict, zone: str) -> None:
    title = html.escape(task["text"])
    note = html.escape(task.get("notes", ""))
    project = task.get("project", "")
    chips = project_chip(project)
    owner = task.get("owner", "")
    if owner:
        chips += f'<span class="eai-chip owner">👤 {html.escape(owner)}</span>'
    elif zone == "Delegate to Human":
        chips += '<span class="eai-chip noowner">👤 Sin responsable</span>'
    due = parse_due(task.get("due"))
    if due:
        chips += (f'<span class="eai-chip late">⚠️ Vencida {fmt_date(due)}</span>' if is_late(task)
                  else f'<span class="eai-chip due">📅 {fmt_date(due)}</span>')
    if task.get("followups"):
        chips += f'<span class="eai-chip fu">💬 {len(task["followups"])}</span>'
    chips += "".join(f'<span class="eai-chip">{html.escape(t)}</span>' for t in task.get("tags", []))
    with st.container(key=f"card_{task['id']}", border=True):
        border = (f'<style>.st-key-card_{task["id"]}.st-key-card_{task["id"]}[class]{{border-left:7px solid {project_color(project)}!important}}</style>'
                  if project else "")
        st.html(border + f'<div class="eai-card-title">{title}</div>'
                + (f'<div class="eai-chips">{chips}</div>' if chips else "")
                + (f'<div class="eai-card-note">📝 {note}</div>' if note else ""))
        if zone == "Delegate to Human":
            okey = f"owner_{task['id']}"
            opts = owner_options(owner)
            st.session_state[okey] = owner or NO_OWNER
            st.selectbox("Responsable", opts, key=okey, label_visibility="collapsed",
                         on_change=lambda tid=task["id"], k=okey: set_owner(tid, st.session_state[k]),
                         help="Asigna quién se encarga. Agrega personas en la vista 👥 Responsables.")
        col_complete, col_move, col_edit = st.columns(3, gap="small")
        if col_complete.button("✓ Hecha", key=f"done_{task['id']}", use_container_width=True):
            complete_task(task["id"])
            st.rerun()
        with col_move.popover("↔ Mover", use_container_width=True):
            destination = st.selectbox(
                "Mover a la zona",
                ACTIVE_ZONES,
                index=ACTIVE_ZONES.index(zone),
                key=f"move_dest_{task['id']}_{ZONE_KEYS[zone]}",
            )
            if st.button("Aplicar cambio", key=f"move_apply_{task['id']}", use_container_width=True):
                move_task(task["id"], destination)
                st.rerun()
        with col_edit.popover("✏️ Editar", use_container_width=True):
            with st.form(key=f"edit_form_{task['id']}"):
                edited_text = st.text_area("Tarea", value=task["text"], height=100)
                edited_tags = st.text_input("Mini tags (separados por |)", value=" | ".join(task.get("tags", [])),
                                            placeholder="👥 Diana | 📁 Organización")
                edited_note = st.text_area("Nota opcional", value=task.get("notes", ""), height=80)
                edited_zone = st.selectbox("Zona", ACTIVE_ZONES, index=ACTIVE_ZONES.index(zone))
                opts = owner_options(owner)
                edited_owner = st.selectbox("Responsable", opts, index=opts.index(owner) if owner in opts else 0)
                new_person = st.text_input("…o escribe un responsable nuevo", placeholder="Nombre")
                popts = project_options(project)
                edited_project = st.selectbox("Proyecto / marca", popts,
                                              index=popts.index(project) if project in popts else 0)
                new_project = st.text_input("…o escribe un proyecto nuevo", placeholder="Ej. Restaurante inteligente")
                edited_due = st.date_input("Fecha compromiso", value=due, format="DD/MM/YYYY")
                if st.form_submit_button("Guardar cambios", type="primary", use_container_width=True):
                    if edited_text.strip():
                        final_owner = add_person(new_person) or edited_owner
                        final_project = add_project(new_project) or edited_project
                        save_task(task["id"], edited_text, edited_tags, edited_note, edited_zone,
                                  owner=final_owner, due=edited_due, project=final_project)
                        st.rerun()
                    else:
                        st.warning("La descripción no puede estar vacía.")


def render_zone(zone: str) -> None:
    icon, hint, _ = META[zone]
    zone_id = ZONE_KEYS[zone]
    with st.container(key=zone_id, border=True, height=306):
        shown = [t for t in st.session_state.board[zone] if visible(t)]
        st.html(f'<div class="eai-zone-head">{icon} {html.escape(zone.upper())} '
                f'<span class="eai-zone-number">{len(shown)}</span></div>'
                f'<div class="eai-zone-sub">{html.escape(hint)}</div>')
        if not shown:
            st.html('<div class="eai-zone-empty">Arrastra una tarjeta aquí</div>')
        for task in shown:
            render_card(task, zone)


def people_message(name: str, tasks: list[dict]) -> str:
    lines = [f"Hola {name}, te comparto el seguimiento de tus pendientes:", ""]
    for i, t in enumerate(tasks, 1):
        d = parse_due(t.get("due"))
        extra = f" — {'VENCIDA, era ' if is_late(t) else ''}para el {fmt_date(d)}" if d else ""
        proj = f"[{t['project']}] " if t.get("project") else ""
        lines.append(f"{i}. {proj}{t['text']}{extra}")
    lines += ["", "¿Me cuentas cómo vas con cada una? Gracias."]
    return "\n".join(lines)


def render_people_view() -> None:
    st.subheader("👥 Responsables y seguimiento")
    st.caption("Asigna responsables desde cada tarjeta (en Delegate to Human hay un selector directo) o en ✏️ Editar. "
               "Aquí ves qué tiene pendiente cada persona y registras cada seguimiento.")
    active = [t for z in ACTIVE_ZONES for t in st.session_state.board[z]]
    done = st.session_state.board[DONE]

    with st.expander("➕ Gestionar responsables", expanded=not st.session_state.people):
        with st.form("add_person_form", clear_on_submit=True):
            c1, c2 = st.columns([3, 1])
            name = c1.text_input("Nombre", placeholder="Ej. Diana", label_visibility="collapsed")
            if c2.form_submit_button("Agregar", use_container_width=True, type="primary"):
                if add_person(name):
                    st.rerun()
        for person in list(st.session_state.people):
            count = sum(1 for t in active if t.get("owner") == person)
            a, b = st.columns([4, 1])
            a.write(f"👤 {person} · {count} activas")
            if b.button("Quitar", key=f"rm_person_{person}", use_container_width=True):
                st.session_state.people.remove(person)
                st.rerun()
        st.caption("Quitar a alguien de la lista no borra sus tareas: siguen mostrando su nombre.")

    names = list(st.session_state.people) + sorted(
        {t.get("owner") for t in active + done if t.get("owner") and t.get("owner") not in st.session_state.people})
    unassigned = [t for t in st.session_state.board["Delegate to Human"] if not t.get("owner")]
    if not names and not unassigned:
        st.info("Agrega responsables arriba y asígnalos a las tareas.")
        return

    boxes = []
    for person in names:
        mine = [t for t in active if t.get("owner") == person]
        late = sum(is_late(t) for t in mine)
        fin = sum(1 for t in done if t.get("owner") == person)
        extra = f' · <span class="late">{late} vencidas</span>' if late else ""
        boxes.append(f'<div class="eai-person"><b>👤 {html.escape(person)}</b><div class="n">{len(mine)}</div>'
                     f'<div class="s">activas · {fin} completadas{extra}</div></div>')
    if unassigned:
        boxes.append(f'<div class="eai-person"><b>⚠️ Sin responsable</b><div class="n">{len(unassigned)}</div>'
                     f'<div class="s">en Delegate to Human</div></div>')
    cols = st.columns(min(4, len(boxes)))
    for i, box in enumerate(boxes):
        cols[i % len(cols)].html(box)

    options = names + (["⚠️ Sin responsable"] if unassigned else [])
    who = st.selectbox("Ver tareas de", options, key="people_who")

    if who == "⚠️ Sin responsable":
        st.caption("Tareas de Delegate to Human que todavía no tienen responsable.")
        for t in unassigned:
            with st.container(border=True):
                a, b = st.columns([3, 2])
                a.write(t["text"])
                k = f"assign_{t['id']}"
                st.session_state[k] = NO_OWNER
                b.selectbox("Asignar a", owner_options(), key=k,
                            on_change=lambda tid=t["id"], kk=k: set_owner(tid, st.session_state[kk]))
        return

    mine = [t for t in active if t.get("owner") == who]
    mine.sort(key=lambda t: (not is_late(t), parse_due(t.get("due")) or date.max))
    if not mine:
        st.success(f"{who} no tiene tareas activas.")
    for t in mine:
        zone, _ = find_task(t["id"])
        d = parse_due(t.get("due"))
        if is_late(t):
            badge = f'<span class="eai-chip late">⚠️ Vencida {fmt_date(d)}</span>'
        elif d:
            badge = f'<span class="eai-chip due">📅 {fmt_date(d)}</span>'
        else:
            badge = '<span class="eai-chip">Sin fecha</span>'
        with st.container(border=True):
            st.html(f'<div class="eai-card-title">{html.escape(t["text"])}</div>'
                    f'<div class="eai-chips">{project_chip(t.get("project", ""))}'
                    f'<span class="eai-chip">{html.escape(zone or "")}</span>{badge}</div>')
            fus = t.get("followups", [])
            for f in fus[-3:]:
                st.html(f'<div class="eai-fu"><b>{html.escape(f["date"])}</b> · {html.escape(f["text"])}</div>')
            if len(fus) > 3:
                st.caption(f"+{len(fus) - 3} seguimientos anteriores (en 💬 Seguimiento)")
            c1, c2, c3 = st.columns(3)
            with c1.popover("💬 Seguimiento", use_container_width=True):
                with st.form(f"fu_{t['id']}", clear_on_submit=True):
                    txt = st.text_area("¿Qué te dijo o qué acordaron?", height=90)
                    new_due = st.date_input("Nueva fecha compromiso (opcional)", value=None, format="DD/MM/YYYY")
                    if st.form_submit_button("Guardar seguimiento", type="primary", use_container_width=True):
                        if txt.strip():
                            add_followup(t["id"], txt, new_due)
                            st.rerun()
                        else:
                            st.warning("Escribe el seguimiento.")
                for f in reversed(fus):
                    st.caption(f"{f['date']} · {f['text']}")
            with c2.popover("👤 Reasignar", use_container_width=True):
                k = f"reassign_{t['id']}"
                st.session_state[k] = who
                st.selectbox("Responsable", owner_options(who), key=k,
                             on_change=lambda tid=t["id"], kk=k: set_owner(tid, st.session_state[kk]))
            if c3.button("✓ Hecha", key=f"pdone_{t['id']}", use_container_width=True):
                complete_task(t["id"])
                st.rerun()
    if mine:
        st.markdown(f"**Mensaje para {who}** · cópialo con el botón de la esquina y envíaselo")
        st.code(people_message(who, mine), language=None, wrap_lines=True)
    fin = [t for t in done if t.get("owner") == who]
    if fin:
        with st.expander(f"✅ Completadas por {who} ({len(fin)})"):
            for t in fin:
                st.write(f"✓ {t['text']} · {t.get('completed_at', '')}")


st.title("🧠 Automatizaciones e Inteligencia Artificial")
st.caption("Pega tareas en bloque · Etiquétalas · Muévelas entre cinco zonas · Marca las completadas")

with st.sidebar:
    st.header("💾 Guardar y recuperar")
    if CLOUD and not st.session_state.get("cloud_error"):
        st.success("Guardado en la nube. Quien abra este enlace ve el mismo tablero.")
        if st.button("🔄 Traer lo último", use_container_width=True):
            st.rerun()
    elif CLOUD:
        st.error(f"No se pudo conectar con la nube: {st.session_state.cloud_error}")
    else:
        st.caption("Tus cambios viven en esta sesión. Configura SUPABASE_URL y SUPABASE_KEY en Secrets "
                   "para guardarlos y compartirlos, o descarga un JSON.")
    snapshot = []
    for zone, rows in st.session_state.board.items():
        for task in rows:
            record = dict(task)
            record["completed"] = zone == DONE
            if zone != DONE:
                record["zone"] = zone
            snapshot.append(record)
    st.download_button("⬇️ Descargar tareas.json", json.dumps(snapshot, ensure_ascii=False, indent=2),
                       file_name="eisenhower_tareas.json", mime="application/json", use_container_width=True)
    with st.expander("📥 Restaurar desde JSON"):
        st.text_area("Pega aquí el contenido del archivo JSON", key="json_input", height=160)
        st.button("Restaurar tareas", on_click=import_json, use_container_width=True, type="primary")
    st.divider()
    with st.expander("🏷️ Proyectos / marcas", expanded=not st.session_state.projects):
        with st.form("add_project_form", clear_on_submit=True):
            new_name = st.text_input("Nombre del proyecto", placeholder="Ej. Educate")
            new_color = st.color_picker("Color", PALETTE[len(st.session_state.projects) % len(PALETTE)])
            if st.form_submit_button("Agregar proyecto", use_container_width=True, type="primary"):
                if add_project(new_name, new_color):
                    st.rerun()
        for proj in list(st.session_state.projects):
            count = sum(1 for t in all_tasks() if t.get("project") == proj["name"])
            pa, pb, pcol = st.columns([3, 1, 1], vertical_alignment="center")
            pa.html(project_chip(proj["name"]) + f' <span style="font-size:12px;opacity:.7">{count}</span>')
            picked = pb.color_picker("Color", proj["color"], key=f"pcolor_{proj['name']}", label_visibility="collapsed")
            if picked != proj["color"]:
                proj["color"] = picked
            if pcol.button("✕", key=f"rmproj_{proj['name']}", help="Quitar de la lista (las tareas conservan el nombre)"):
                st.session_state.projects.remove(proj)
                st.rerun()
    st.markdown("**Mini tags**\n\n" "Puedes agregar etiquetas como `👥 Miriam`, `💳 Compra / acceso` o `🤖 IA`. "
                "Sepáralas con `|`. Las etiquetas explican una tarea: **la zona** define su prioridad o destino.")
    st.caption("Arrastrar tarjetas usa el componente comunitario streamlit-dnd. Si no funciona en tu navegador, usa ↔ Mover.")

with st.expander("➕ Pegar nuevas tareas masivas", expanded=not bool(all_tasks())):
    st.write("Pega toda la lista. Las tareas nuevas entran a **Sin clasificar**; las que ya existen se conservan.")
    st.text_area("Lista de tareas", key="bulk_input", height=150,
                 placeholder="- Corregir números telefónicos\n- Crear enlace de pago en Stripe\n- Programar recordatorios del webinar")
    bulk_opts = project_options(allow_new=True)
    if st.session_state.get("bulk_project") not in bulk_opts:
        st.session_state.bulk_project = NO_PROJECT
    pc1, pc2 = st.columns(2)
    pc1.selectbox("Proyecto / marca de estas tareas", bulk_opts, key="bulk_project",
                  help="Todas las tareas que pegues ahora quedan marcadas con este proyecto.")
    if st.session_state.get("bulk_project") == NEW_PROJECT:
        pc2.text_input("Nombre del proyecto nuevo", key="bulk_new_project", placeholder="Ej. Restaurante inteligente")
    st.checkbox("Dividir enumeraciones claras en subtareas (sin usar IA externa)", key="bulk_split")
    bc1, bc2 = st.columns([2, 1])
    bc1.button("➕ Agregar todas las tareas", key="bulk_add", type="primary", on_click=add_bulk,
               use_container_width=True)
    bc2.button("📋 Usar texto de ejemplo", on_click=fill_example, use_container_width=True)

if st.session_state.flash:
    st.info(st.session_state.flash)
    st.session_state.flash = ""

active_count = sum(len(st.session_state.board[z]) for z in ACTIVE_ZONES)
done_count = len(st.session_state.board[DONE])
pending_count = len(st.session_state.board["Sin clasificar"])
total = active_count + done_count
k1, k2, k3, k4 = st.columns(4)
k1.metric("Activas", active_count)
k2.metric("Sin clasificar", pending_count)
k3.metric("Completadas", done_count)
k4.metric("Avance", f"{(100*done_count/total):.0f}%" if total else "0%")

view = st.segmented_control("Vista", ["🧩 Matriz", "🏷️ Clasificar", "👥 Responsables", "✅ Completadas"],
                            default="🧩 Matriz", key="view", label_visibility="collapsed")

if view == "🏷️ Clasificar":
    st.subheader("🏷️ Etiqueta tus tareas")
    st.caption("Selecciona una zona para cada tarea. El cambio es inmediato y la tarea aparecerá en ese cuadro de la matriz.")
    active = [t for z in ACTIVE_ZONES for t in st.session_state.board[z]]
    if not active:
        st.info("No hay tareas activas. Agrégalas desde la sección de tareas masivas.")
    else:
        show_only_pending = st.checkbox("Solo mostrar sin clasificar", value=True)
        selected = [t for t in active if t["zone"] == "Sin clasificar"] if show_only_pending else active
        if not selected:
            st.success("Todas tus tareas tienen una zona. Desactiva el filtro para verlas todas.")
        for task in selected:
            current_zone, _ = find_task(task["id"])
            with st.container(border=True):
                left, right = st.columns([2.1, 1])
                left.html(project_chip(task.get("project", "")) + f'<div>{html.escape(task["text"])}</div>')
                key = f"classify_{task['id']}"
                st.session_state[key] = current_zone
                def _on_classify(tid=task["id"], widget_key=key):
                    move_task(tid, st.session_state[widget_key])
                right.selectbox("Zona", ACTIVE_ZONES,
                                index=ACTIVE_ZONES.index(current_zone),
                                key=key, on_change=_on_classify)
                with st.expander("✏️ Editar texto, mini tags o dividir en subtareas"):
                    with st.form(key=f"class_edit_{task['id']}"):
                        txt = st.text_area("Texto", value=task["text"])
                        mini = st.text_input("Mini tags (separar con |)", value=" | ".join(task.get("tags", [])))
                        note = st.text_input("Nota opcional", value=task.get("notes", ""))
                        if st.form_submit_button("Guardar", type="primary"):
                            save_task(task["id"], txt, mini, note, current_zone)
                            st.rerun()
                    suggested = proposed_subtasks(task["text"])
                    if suggested:
                        st.caption("Subtareas sugeridas por enumeración (puedes editarlas):")
                    pieces = st.text_area("Una subtarea por línea", value="\n".join(suggested),
                                         key=f"split_{task['id']}", height=100,
                                         placeholder="Subtarea 1\nSubtarea 2")
                    if st.button("Crear subtareas y reemplazar la tarea principal", key=f"split_submit_{task['id']}"):
                        parts = extract_tasks(pieces)
                        if len(parts) < 2:
                            st.warning("Escribe al menos dos subtareas.")
                        else:
                            idx = st.session_state.board[current_zone].index(task)
                            st.session_state.board[current_zone][idx:idx + 1] = [
                                new_task(s, zone=current_zone, notes=task.get("notes", ""),
                                         tags=task.get("tags", []), owner=task.get("owner", ""),
                                         project=task.get("project", "")) for s in parts
                            ]
                            st.rerun()

elif view == "👥 Responsables":
    render_people_view()

elif view == "✅ Completadas":
    st.subheader(f"✅ Completadas ({done_count})")
    st.caption("Cuando marcas una tarea como hecha, sale de la matriz y queda aquí. Puedes restaurarla a su zona anterior.")
    if not done_count:
        st.info("Todavía no has completado tareas.")
    for task in st.session_state.board[DONE]:
        with st.container(border=True):
            c1, c2 = st.columns([4, 1])
            c1.markdown(f"**{task['text']}**")
            chips = project_chip(task.get("project", "")) + "".join(
                f'<span class="eai-chip">{html.escape(tag)}</span>' for tag in task.get("tags", []))
            if chips:
                c1.html(f'<div class="eai-chips">{chips}</div>')
            if task.get("notes"):
                c1.caption(f"📝 {task['notes']}")
            who_did = f" · 👤 {task['owner']}" if task.get("owner") else ""
            c1.caption(f"Terminada: {task.get('completed_at') or 'Sin fecha'} · Antes: {task.get('last_zone', 'Sin clasificar')}{who_did}")
            if c2.button("↩ Restaurar", key=f"restore_{task['id']}", use_container_width=True):
                restore_task(task["id"])
                st.rerun()

else:
    st.markdown("#### 🧩 Matriz de 5 zonas — arrastra las tarjetas como en un pipeline")
    st.caption("Arrastra por la esquina de cada tarjeta para cambiarla de cuadro. También puedes usar ↔ Mover o ✓ Hecha.")
    filter_opts = project_names() + [SIN_PROYECTO]
    st.session_state.proj_filter = [p for p in st.session_state.get("proj_filter", []) if p in filter_opts]
    st.multiselect("Ver proyectos", filter_opts, key="proj_filter", placeholder="Todos los proyectos",
                   help="Filtra la matriz por marca o proyecto. Vacío = todos.")
    filtering = bool(st.session_state.proj_filter)
    draggable_keys: list[str] = []
    inbox_shown = [t for t in st.session_state.board["Sin clasificar"] if visible(t)]
    if inbox_shown:
        with st.expander(f"📥 Bandeja sin clasificar · {len(inbox_shown)} tareas (puedes arrastrarlas a la matriz)", expanded=True):
            with st.container(key=ZONE_KEYS["Sin clasificar"], border=True, height=235):
                draggable_keys.append(ZONE_KEYS["Sin clasificar"])
                for task in inbox_shown:
                    render_card(task, "Sin clasificar")
    with st.container(key="matrix_shell", border=False):
        upper_left, upper_right = st.columns(2, gap="small")
        with upper_left:
            render_zone("Do Now")
        with upper_right:
            render_zone("Schedule")
        lower_left, lower_mid, lower_right = st.columns(3, gap="small")
        with lower_left:
            render_zone("Delegate to Human")
        with lower_mid:
            render_zone("Delegate to AI")
        with lower_right:
            render_zone("Eliminate")
    draggable_keys.extend(ZONE_KEYS[zone] for zone in MATRIX_ZONES)

    if filtering:
        st.caption("Mientras filtras por proyecto el arrastre se desactiva; usa ↔ Mover o quita el filtro.")
    elif dnd is not None:
        try:
            move_event = dnd(*draggable_keys, handle=True, handle_icon="⠿",
                             indicator="ghost", color="#90d3ff", key="eai_dragdrop")
            if move_event:
                mapping = {ZONE_KEYS[zone]: st.session_state.board[zone] for zone in ACTIVE_ZONES
                           if ZONE_KEYS[zone] in draggable_keys}
                apply_move(move_event, mapping)
                for zone in ACTIVE_ZONES:
                    for item in st.session_state.board[zone]:
                        item["zone"] = zone
                st.rerun()
        except Exception as exc:
            st.warning(f"El arrastre no está disponible en esta sesión: {exc}. Usa el botón ↔ Mover.")
    else:
        st.info("Para activar el arrastre instala streamlit-dnd==0.2.0. Mientras tanto puedes usar ↔ Mover.")

    with st.expander(f"✅ Completadas ({done_count}) · historial", expanded=False):
        if not done_count:
            st.caption("Al pulsar ✓ Hecha, la tarea desaparecerá de la matriz y quedará guardada aquí.")
        for task in st.session_state.board[DONE]:
            r1, r2 = st.columns([5, 1])
            r1.write(f"✓ {task['text']}")
            if r2.button("↩ Restaurar", key=f"quick_restore_{task['id']}", use_container_width=True):
                restore_task(task["id"])
                st.rerun()

st.caption("Los mini tags son notas cortas; no mueven tareas. La zona decide dónde aparece cada tarjeta. "
           + ("Cada cambio se guarda en la nube y lo ve cualquiera con el enlace."
              if CLOUD else "Los datos se guardan durante la sesión; usa el JSON de la barra lateral para conservarlos."))

# Guarda cambios hechos durante esta ejecución (los de botones con st.rerun se guardan al inicio de la siguiente)
cloud_sync(pull=False)
