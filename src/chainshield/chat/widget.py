from datetime import datetime
from html import escape
import os
import re

import streamlit as st

from chainshield.chat.agent import Agent
from chainshield.chat.brain import Answer, Brain
from chainshield.chat.llm import MAX_CALLS, Luna
from chainshield.services.types import ServiceFault

HISTORY = 60
KEY_RE = re.compile(r'(?:sk-or-v1-[A-Za-z0-9_-]{12,}|sk-[A-Za-z0-9_-]{24,})')
DOTS = {'ok': 'ok', 'skipped': 'sk', 'review_required': 'rv'}
SYMBOLS = {'ok': '✓', 'skipped': '–'}
INPUT_FAULTS = ('PROVIDER_INPUT', 'PROVIDER_INPUT_LIMIT')
TURN_OFF = ('PROVIDER_CALL_LIMIT', 'PROVIDER_AUTH', 'PROVIDER_BUDGET', 'PROVIDER_COST')

CSS = """
<style>
.st-key-ask_cs_fab {position: fixed; bottom: 28px; right: 28px; z-index: 1000; width: auto !important;}
.st-key-ask_cs_fab button {width: 62px; height: 62px; border-radius: 50%; border: none; padding: 0;
  background: linear-gradient(135deg, #4f46e5, #7c3aed); color: #fff; box-shadow: 0 10px 30px rgba(79,70,229,.45);}
.st-key-ask_cs_fab button:hover {transform: scale(1.06); color: #fff;}
.st-key-ask_cs_fab button [data-testid="stIconMaterial"] {font-size: 28px;}
div[data-testid="stPopoverBody"]:has(.st-key-ask_cs_panel) {width: 410px; max-width: calc(100vw - 32px); padding: 0;
  border: none; border-radius: 20px; overflow-x: hidden; overflow-y: auto; background: #f7f7fb; box-shadow: 0 24px 60px rgba(15,23,42,.28);}
.st-key-ask_cs_panel {gap: 0;}
.cs-head {background: linear-gradient(135deg, #4f46e5, #7c3aed); color: #fff; padding: 15px 18px; display: flex; gap: 12px; align-items: center;}
.cs-avatar {width: 38px; height: 38px; border-radius: 50%; background: rgba(255,255,255,.2); display: flex;
  align-items: center; justify-content: center; font-size: 19px; flex: none;}
.cs-head b {font-size: 16px; display: block;} .cs-head small {opacity: .9; font-size: 12px;}
.cs-case {padding: 8px 14px; background: #fff; border-bottom: 1px solid #ececf2; font-size: 12px; color: #6b7280;
  display: flex; flex-wrap: wrap; gap: 6px; align-items: center;}
.cs-pill {border-radius: 14px; background: #eef2ff; color: #3730a3; padding: 2px 10px;}
.cs-empty {color: #9ca3af;}
div[data-testid="stLayoutWrapper"]:has(> .st-key-ask_cs_log), .st-key-ask_cs_log {height: clamp(140px, calc(70vh - 376px), 440px) !important;
  min-height: 0 !important; flex: none !important;}
.st-key-ask_cs_log {padding: 12px 14px 4px;}
.cs-row {display: flex; gap: 8px; margin: 6px 0; align-items: flex-end;}
.cs-row.user {justify-content: flex-end;}
.cs-row > div:last-child {min-width: 0; max-width: 88%;}
.cs-mini {width: 28px; height: 28px; border-radius: 50%; background: linear-gradient(135deg, #4f46e5, #7c3aed); color: #fff;
  display: flex; align-items: center; justify-content: center; font-size: 14px; flex: none;}
.cs-bubble {padding: 11px 14px; font-size: 14px; line-height: 1.45; color: #1f2937; background: #fff; overflow: hidden;
  border-radius: 18px 18px 18px 4px; box-shadow: 0 1px 2px rgba(15,23,42,.08);}
.cs-row.user .cs-bubble {background: linear-gradient(135deg, #4f46e5, #6d28d9); color: #fff; border-radius: 18px 18px 4px 18px;}
.cs-time {font-size: 11px; color: #9ca3af; margin-top: 4px;}
.cs-row.user .cs-time {text-align: right;}
.cs-bubble .cs-h {font-size: 15px; font-weight: 650; margin-bottom: 4px;}
.cs-bubble .cs-h em {font-style: normal; color: #b45309;}
.cs-track {display: flex; gap: 4px; margin: 10px 0 6px; font-size: 10.5px; color: #6b7280;}
.cs-track div {flex: 1; text-align: center;}
.cs-track i {display: block; margin: 0 auto 3px; width: 20px; height: 20px; border-radius: 50%; font-style: normal;
  line-height: 20px; font-size: 11px; color: #fff; background: #ef4444;}
.cs-track .ok i {background: #10b981;} .cs-track .sk i {background: #cbd5e1;} .cs-track .rv i {background: #f59e0b;}
.cs-bar {display: inline-block; height: 7px; border-radius: 4px; background: #f59e0b; vertical-align: middle; margin: 0 6px 0 4px;}
.cs-fact {font-size: 12.5px; color: #374151; margin: 4px 0;}
.cs-bubble details {margin-top: 8px; border: 1px solid #e5e7eb; border-radius: 12px; background: #fafafe;}
.cs-bubble summary {cursor: pointer; padding: 8px 11px; font-size: 12.5px; font-weight: 600; color: #4338ca; list-style: none;}
.cs-bubble summary::-webkit-details-marker {display: none;}
.cs-bubble summary::before {content: "▸ ";}
.cs-bubble details[open] summary::before {content: "▾ ";}
.cs-in {padding: 0 11px 10px; font-size: 12px; color: #374151;}
.cs-step {display: grid; grid-template-columns: 14px 1fr auto; gap: 6px; padding: 5px 0; border-top: 1px dashed #ececf2;}
.cs-step small {display: block; color: #6b7280;}
.cs-d {width: 10px; height: 10px; border-radius: 50%; margin-top: 4px; background: #ef4444;}
.cs-d.ok {background: #10b981;} .cs-d.sk {background: #cbd5e1;} .cs-d.rv {background: #f59e0b;}
.cs-ms {color: #6b7280; font-variant-numeric: tabular-nums;}
.cs-card {margin-top: 8px; border: 1px solid #e5e7eb; border-radius: 12px; max-height: 220px; overflow: auto; background: #fafafa;}
.cs-card table {border-collapse: collapse; width: 100%; font-size: 12px;}
.cs-card th, .cs-card td {border: none !important;}
.cs-card th {position: sticky; top: 0; background: #eef2ff; color: #3730a3; text-align: left; padding: 6px 8px;}
.cs-card td {padding: 6px 8px; border-top: 1px solid #f1f1f4 !important; color: #374151; white-space: nowrap;}
.cs-quote {margin: 6px 0; padding: 7px 9px; border-left: 3px solid #7c3aed; background: #f5f3ff; border-radius: 8px; color: #374151;}
.cs-src {display: inline-block; margin-top: 3px; font-size: 11px; color: #6d28d9; background: #ede9fe; padding: 1px 7px; border-radius: 9px; word-break: break-all;}
.cs-tools {margin-top: 8px; font-size: 11px; color: #6b7280;}
.st-key-ask_cs_compose {padding: 8px 12px 4px; background: #fff; border-top: 1px solid #ececf2;}
.st-key-ask_cs_compose [data-testid="stChatInput"] {border: 1px solid #e0e0ea !important; border-radius: 24px !important;}
.st-key-ask_cs_compose [data-testid="stChatInput"] div, .st-key-ask_cs_compose textarea {background-color: #f3f4f8 !important; color: #111827 !important;}
.st-key-ask_cs_compose button {background: #4f46e5 !important; color: #fff !important; border-radius: 50% !important;}
.st-key-ask_cs_foot {padding: 0 16px 8px; background: #fff;}
.st-key-ask_cs_foot p, .st-key-ask_cs_foot label {font-size: 12px !important; color: #6b7280 !important;}
.st-key-ask_cs_foot button, .st-key-ask_cs_ai button {font-size: 12px; color: #6d28d9; padding: 0; min-height: 0;}
.st-key-ask_cs_ai {padding: 0 16px 10px; background: #fff;}
.st-key-ask_cs_ai p {font-size: 11.5px !important; color: #6b7280 !important;}
.st-key-ask_cs_ai input {font-size: 12px; padding: 6px 10px;}
</style>
"""


def rich(text):
    text = escape(text)
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'(?<![\w*])\*(?!\s)(.+?)\*(?!\w)', r'<i>\1</i>', text)
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', text)
    lines = []
    for line in text.split('\n'):
        if re.match(r'\s*#{1,6}\s', line):
            line = '<b>' + line.lstrip('# ') + '</b>'
        elif re.match(r'\s*[-*]\s', line):
            line = '• ' + line.lstrip()[2:]
        lines.append(line)
    return '<br>'.join(lines)


def cell(key, value):
    match = re.fullmatch(r'(\d+(?:\.\d+)?)%', str(value))
    bar = f'<span class="cs-bar" style="width:{float(match.group(1)) * .4:.0f}px"></span>' if match and 'risk' in key.lower() else ''
    return f"<td>{bar}{escape(' '.join(str(value).split()))}</td>"


def ms(value):
    return f'{value / 1000:.1f} s' if value >= 1000 else f'{value:.0f} ms' if value >= 1 else '<1 ms'


def body(answer):
    html = ''
    if answer.headline:
        html += '<div class="cs-h">' + re.sub(r'(\d+(?:\.\d+)?%)', r'<em>\1</em>', escape(answer.headline)) + '</div>'
    html += f'<div>{rich(answer.text)}</div>'
    if answer.trace:
        html += '<div class="cs-track">' + ''.join(
            f'<div class="{DOTS.get(t["status"], "")}"><i>{SYMBOLS.get(t["status"], "!")}</i>'
            f'{escape(t["short"])}</div>' for t in answer.trace) + '</div>'
    if answer.reasons:
        html += '<div class="cs-fact">What pushed the score up (+) or down (−):</div>' + ''.join(
            f'<div class="cs-fact">{escape(name)}<span class="cs-bar" style="width:{min(abs(v) * 100, 90):.0f}px"></span>{v:+.3f}</div>'
            for name, v in answer.reasons)
    html += ''.join(f'<div class="cs-fact">{escape(f)}</div>' for f in answer.facts)
    if answer.table:
        keys = list(dict.fromkeys(k for row in answer.table for k in row))
        head = ''.join(f'<th>{escape(k)}</th>' for k in keys)
        rows = ''.join('<tr>' + ''.join(cell(k, row.get(k, '—')) for k in keys) + '</tr>' for row in answer.table)
        html += f'<div class="cs-card"><table><tr>{head}</tr>{rows}</table></div>'
    if answer.trace:
        total = sum(t['ms'] or 0 for t in answer.trace)
        steps = ''.join(f'<div class="cs-step"><span class="cs-d {DOTS.get(t["status"], "")}"></span><span>{escape(t["label"])}'
                        f'<small>{escape(" ".join(str(t["detail"]).split()))}</small></span><span class="cs-ms">{escape(str(t["status"]).replace("_", " "))} · {ms(t["ms"] or 0)}</span></div>'
                        for t in answer.trace)
        checks = f'<div class="cs-fact">{answer.checks[0]} of {answer.checks[1]} integrity checks held.</div>' if answer.checks else ''
        html += f'<details><summary>How I got this · {len(answer.trace)} steps · {ms(total)}</summary><div class="cs-in">{steps}{checks}</div></details>'
    if answer.open:
        items = ''.join(f'<li>{escape(q)}</li>' for q in answer.open)
        html += f'<details><summary>Still needs checking ({len(answer.open)})</summary><div class="cs-in"><ul>{items}</ul></div></details>'
    if answer.quotes:
        quotes = ''.join(f'<div class="cs-quote">{rich(q["text"])}<br><span class="cs-src">{escape(q["source"])}</span></div>'
                         for q in answer.quotes)
        if answer.trace:
            html += f'<details><summary>Related passages ({len(answer.quotes)})</summary><div class="cs-in">{quotes}</div></details>'
        else:
            html += quotes
    if answer.steps:
        html += '<div class="cs-tools">' + ' · '.join(escape(s) for s in answer.steps) + '</div>'
    return html


def bubble(role, answer, time):
    inner = rich(answer.text) if role == 'user' else body(answer)
    avatar = '' if role == 'user' else '<div class="cs-mini">🛡️</div>'
    return (f'<div class="cs-row {role}">{avatar}<div><div class="cs-bubble">{inner}</div>'
            f'<div class="cs-time">{time}</div></div></div>')


def typed():
    text = (st.session_state.get('ask_cs_input') or '').strip()
    if text:
        state = st.session_state['_ask_cs']
        text = KEY_RE.sub('[key removed]', text)
        state['history'] = (state['history'] + [('user', Answer(text), datetime.now().strftime('%H:%M'))])[-HISTORY:]
        state['pending'] = text


def new_chat():
    st.session_state['_ask_cs'].update(history=[], memory=[], selection=[], messages=[], last_order=None)


def connect():
    state = st.session_state['_ask_cs']
    key = (st.session_state.get('ask_cs_key') or '').strip()
    st.session_state['ask_cs_key'] = ''
    if not key:
        return
    try:
        llm = Luna(key, calls=state.get('ai_calls', 0), cost=state.get('ai_cost', 0.0))
        llm.verify()
        state['llm'] = llm
        state.pop('key_error', None)
    except ServiceFault as error:
        state['key_error'] = f'Key not accepted: {error.message[:1].lower()}{error.message[1:]}.'


def disconnect():
    state = st.session_state['_ask_cs']
    llm = state.pop('llm', None)
    if llm:
        state.update(ai_calls=llm.calls, ai_cost=llm.cost)
        llm.close()
    state['disconnected'] = True


def respond(brain, state, text):
    if not state.get('llm'):
        return brain.answer(text)
    try:
        return Agent(brain, state['llm'], state['memory']).run(text)
    except ServiceFault as error:
        reason = error.message
        if error.code in INPUT_FAULTS:
            return Answer(f'⚠️ I could not send that to the AI: {reason}.')
        if error.code in TURN_OFF:
            disconnect()
            state['key_error'] = f'AI turned off: {reason[:1].lower()}{reason[1:]}.'
    except Exception:
        reason = 'something went wrong'
    answer = brain.answer(text)
    answer.text = f'⚠️ The AI is unavailable right now ({reason}). Built-in answer instead:\n\n' + answer.text
    return answer


def pills(brain, state):
    items = [f"Order {i[-4:]} · {escape(brain.orders[i]['destination'])}" for i in state['selection']]
    items += [f"Message {i} · {escape(brain.signals[i]['hazard_hint'] or 'no hazard')}" for i in state['messages']]
    return ''.join(f'<span class="cs-pill">{x}</span>' for x in items) or '<span class="cs-empty">empty · just ask me to add an order</span>'


def head(brain, state, mode):
    return ('<div class="cs-head"><div class="cs-avatar">🛡️</div><div><b>Ask ChainShield</b>'
            f'<small>{mode} · nothing outside this app is changed</small></div></div>'
            f'<div class="cs-case"><b>Case</b>{pills(brain, state)}</div>')


@st.fragment
def panel(brain, state):
    pending = state.pop('pending', None)
    mode = 'AI agent on GPT-6 Luna' if state.get('llm') else 'AI off · basic answers'
    top = st.empty()
    top.markdown(head(brain, state, mode), unsafe_allow_html=True)
    with st.container(height=260, border=False, autoscroll=True, key="ask_cs_log"):
        st.markdown(bubble('assistant', Answer("Hi! Ask me anything about your orders, disaster messages, models or guides, "
                                               "or tell me what to do, like *add 1006 and SIG-01 to my case and investigate it*."), ''),
                    unsafe_allow_html=True)
        for role, answer, time in state['history']:
            st.markdown(bubble(role, answer, time), unsafe_allow_html=True)
        if pending:
            with st.spinner('Thinking…'):
                answer = respond(brain, state, pending)
            entry = ('assistant', answer, datetime.now().strftime('%H:%M'))
            state['history'] = (state['history'] + [entry])[-HISTORY:]
            st.markdown(bubble(*entry), unsafe_allow_html=True)
    mode = 'AI agent on GPT-6 Luna' if state.get('llm') else 'AI off · basic answers'
    top.markdown(head(brain, state, mode), unsafe_allow_html=True)
    with st.container(key='ask_cs_compose'):
        st.chat_input('Ask or tell me what to do…', key='ask_cs_input', max_chars=1000, on_submit=typed)
    with st.container(horizontal=True, key='ask_cs_foot', vertical_alignment='center'):
        st.button('↺ New chat', type='tertiary', key='ask_cs_new', on_click=new_chat)
    with st.container(horizontal=True, key='ask_cs_ai', vertical_alignment='center'):
        llm = state.get('llm')
        if llm:
            st.markdown(f'{MAX_CALLS - llm.calls} AI calls left · ${llm.cost:.4f} spent · questions go to OpenRouter')
            st.button('Turn AI off', type='tertiary', key='ask_cs_off', on_click=disconnect)
        else:
            st.text_input('OpenRouter key', type='password', key='ask_cs_key', on_change=connect, label_visibility='collapsed',
                          placeholder='Paste an OpenRouter key to turn the AI on')
            st.markdown(state.get('key_error') or 'Needs a key with a fixed limit of USD 0.50 or less. It stays in this session only.')


def render(runtime, root):
    state = st.session_state.setdefault('_ask_cs', {'history': [], 'memory': [], 'eligible': False})
    key = os.environ.get('CHAINSHIELD_OPENROUTER_KEY')
    if key and not state.get('llm') and not state.get('disconnected'):
        try:
            state['llm'] = Luna(key, calls=state.get('ai_calls', 0), cost=state.get('ai_cost', 0.0))
        except ServiceFault as error:
            state['key_error'] = error.message
    declared = (st.session_state.get('_cs3_board') or {}).get('declared_suitability', False)
    state['eligible'] = bool(st.session_state.get('v3_demo_suitability')) or bool(declared)
    st.markdown(CSS, unsafe_allow_html=True)
    with st.container(key='ask_cs_fab'), st.popover(' ', icon=':material/chat:', key='ask_cs_pop'):
        with st.container(key='ask_cs_panel'):
            panel(Brain(runtime, root, state), state)
