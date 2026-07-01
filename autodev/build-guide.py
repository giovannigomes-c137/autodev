#!/usr/bin/env python3
"""AutoDev user guide -> a polished 16:9 PDF. Usage: python build-guide.py --out <file.pdf>"""
import argparse
import os
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit

W, H = 960.0, 540.0
ACCENT = HexColor("#0f766e")
ACCENT_SOFT = HexColor("#c7f0ea")
INK = HexColor("#1f2937")
MUTED = HexColor("#6b7280")
LIGHT = HexColor("#f0fdfa")
BORDER = HexColor("#d8d8d2")
TERM_BG = HexColor("#0b1220")
TERM_FG = HexColor("#7ee0cd")


def footer(c, label, page):
    c.setStrokeColor(BORDER); c.setLineWidth(0.5); c.line(48, 30, W - 48, 30)
    c.setFillColor(MUTED); c.setFont("Helvetica", 8)
    c.drawString(48, 18, label); c.drawRightString(W - 48, 18, str(page))


def header(c, title, kicker=None):
    c.setFillColor(ACCENT); c.rect(0, H - 78, W, 78, fill=1, stroke=0)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 23); c.drawString(48, H - 52, title)
    if kicker:
        c.setFillColor(ACCENT_SOFT); c.setFont("Helvetica", 10); c.drawString(48, H - 68, kicker)


def bullets(c, items, x, y, w, size=13, leading=22, color=INK):
    for it in items:
        bold = it.startswith("**")
        txt = it[2:] if bold else it
        c.setFillColor(ACCENT); c.circle(x + 3, y + 4.5, 2.3, fill=1, stroke=0)
        c.setFillColor(color); c.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        for ln in simpleSplit(txt, "Helvetica", size, w - 16):
            c.drawString(x + 14, y, ln); y -= leading
        y -= 5
    return y


def cmdbox(c, x, y, w, lines, size=11):
    h = 12 + len(lines) * 16
    c.setFillColor(TERM_BG); c.roundRect(x, y - h, w, h, 6, fill=1, stroke=0)
    c.setFillColor(TERM_FG); c.setFont("Courier-Bold", size)
    yy = y - 18
    for ln in lines:
        c.drawString(x + 12, yy, ln); yy -= 16
    return y - h - 10


def title_slide(c):
    c.setFillColor(white); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(ACCENT); c.rect(0, 0, 16, H, fill=1, stroke=0)
    c.setFillColor(MUTED); c.setFont("Helvetica-Bold", 13); c.drawString(64, H - 150, "A U T O D E V")
    c.setFillColor(INK); c.setFont("Helvetica-Bold", 44); c.drawString(64, H - 210, "Guia de uso")
    c.setFillColor(ACCENT); c.setFont("Helvetica-Bold", 17)
    c.drawString(64, 180, "Comandos, e como comecar, continuar e finalizar um projeto")
    c.setFillColor(MUTED); c.setFont("Helvetica", 12)
    c.drawString(64, 148, "Time de IA multi-agente que roda na sua maquina")
    footer(c, "AutoDev - Guia", 1); c.showPage()


def section_slide(c, page, title, items, kicker=None):
    header(c, title, kicker); bullets(c, items, 48, H - 120, W - 96)
    footer(c, "AutoDev - " + title, page); c.showPage()


def table_slide(c, page, title, headers, rows, widths, kicker=None):
    header(c, title, kicker)
    x = 48; y = H - 110; rowh = 30
    tw = W - 96
    c.setFillColor(ACCENT); c.rect(x, y, tw, 24, fill=1, stroke=0)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 10)
    cx = x + 8
    for i, htext in enumerate(headers):
        c.drawString(cx, y + 7, htext); cx += widths[i]
    y -= rowh
    for r, row in enumerate(rows):
        if r % 2 == 0:
            c.setFillColor(LIGHT); c.rect(x, y, tw, rowh, fill=1, stroke=0)
        cx = x + 8
        for i, cell in enumerate(row):
            mono = cell.startswith("`")
            text = cell[1:] if mono else cell
            c.setFillColor(INK)
            c.setFont("Courier-Bold" if mono else "Helvetica", 9.5 if mono else 10)
            lines = simpleSplit(text, "Courier" if mono else "Helvetica", 9.5 if mono else 10, widths[i] - 12)
            yy = y + rowh - 13
            for ln in lines[:2]:
                c.drawString(cx, yy, ln); yy -= 12
            cx += widths[i]
        y -= rowh
    footer(c, "AutoDev - " + title, page); c.showPage()


def steps_slide(c, page, title, intro, blocks, outro=None, kicker=None):
    header(c, title, kicker)
    y = H - 116
    if intro:
        y = bullets(c, intro, 48, y, W - 96, size=12, leading=19)
    y -= 4
    for cmds in blocks:
        y = cmdbox(c, 48, y, W - 96, cmds)
    if outro:
        y -= 2
        bullets(c, outro, 48, y, W - 96, size=12, leading=19)
    footer(c, "AutoDev - " + title, page); c.showPage()


def closing_slide(c, page):
    c.setFillColor(ACCENT); c.rect(0, 0, W, H, fill=1, stroke=0)
    c.setFillColor(white); c.setFont("Helvetica-Bold", 30); c.drawString(64, H - 220, "Bom proveito!")
    c.setFillColor(ACCENT_SOFT); c.setFont("Helvetica", 14)
    c.drawString(64, H - 268, "Tudo vive em:  ~/.claude/autodev/")
    c.drawString(64, H - 294, "Detalhes completos:  ~/.claude/autodev/README.md")
    footer(c, "AutoDev - Guia", page); c.showPage()


def build(out):
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    c = canvas.Canvas(out, pagesize=(W, H)); c.setTitle("AutoDev - Guia de uso")
    p = 1
    title_slide(c)

    p += 1
    section_slide(c, p, "O que e o AutoDev", [
        "Um time de IA multi-agente que roda na SUA maquina, numa sessao do Claude Code.",
        "Voce descreve a tarefa; ele PLANEJA, CONSTROI em paralelo, REVISA, CORRIGE e ENTREGA.",
        "Entrega = commit + push numa branch de feature + uma apresentacao PDF na Area de Trabalho.",
        "Um time multi-agente completo rodando em 1 computador (sem loops/PIDs/supervisores).",
    ], kicker="visao geral")

    p += 1
    table_slide(c, p, "Os comandos", ["Comando", "O que faz"], [
        ["`/autodev <tarefa>", "Orquestrador do dia a dia: builds em paralelo + revisao. Commita e da push."],
        ["`/autodev-ultra <tarefa>", "Tarefas grandes/arriscadas: pipeline com revisao adversarial exaustiva."],
        ["`autodev-night.ps1", "Modo OVERNIGHT 100% autonomo (sem voce), em worktree isolado."],
        ["`build-deck.py", "Gera a apresentacao PDF das mudancas (roda sozinho no fim de cada corrida)."],
    ], [220, W - 96 - 220], kicker="3 jeitos de rodar + o gerador de slides")

    p += 1
    steps_slide(c, p, "COMECAR um projeto",
                ["O projeto precisa ser um repositorio git."],
                [[
                    "cd C:\\caminho\\do\\seu-projeto",
                    "claude",
                    "/autodev \"adicione um endpoint /health com testes\"",
                ]],
                outro=["Ele cria a branch autodev/<slug>, planeja, e comeca a construir. Acompanhe a narracao."],
                kicker="passo a passo")

    p += 1
    steps_slide(c, p, "CONTINUAR",
                ["O estado fica em .agents/ (PLAN.md, PROGRESS.md) - ele retoma de onde parou.",
                 "Interativo: so rodar /autodev de novo com a proxima tarefa, na mesma branch."],
                [[
                    "/autodev \"agora adicione paginacao e filtros na listagem\"",
                ]],
                outro=["Overnight: re-rodar o MESMO autodev-night.ps1 REUSA o worktree e continua pelo PROGRESS.md."],
                kicker="retomar o trabalho")

    p += 1
    steps_slide(c, p, "FINALIZAR",
                ["Ao terminar: roda lint/typecheck/test, COMMITA e da PUSH na branch.",
                 "Gera a apresentacao PDF na Area de Trabalho: autodev-<slug>-<data>.pdf."],
                [[
                    "git -C <repo> log --oneline        # veja os commits",
                    "git checkout main && git merge autodev/<slug>   # mergeie se gostar",
                ]],
                outro=["Revise a branch ANTES de mergear. Nada nunca vai direto na main."],
                kicker="entregar e revisar")

    p += 1
    steps_slide(c, p, "OVERNIGHT - a noite toda, sozinho",
                ["Roda sem voce, num worktree ISOLADO (sua arvore principal fica intacta)."],
                [[
                    "powershell -ExecutionPolicy Bypass -File $HOME\\.claude\\autodev\\autodev-night.ps1 `",
                    "  -Task \"implemente CRUD de projects com testes\" -RepoPath \"C:\\projeto\"",
                ]],
                outro=["Parar: crie o arquivo  <worktree>\\.agents\\STOP",
                       "Orcamento (ajustavel): -MaxHours 8   -MaxIterations 30   -MaxConsecutiveFailures 3",
                       "De manha: branch autodev/night-<slug> + a apresentacao PDF na Area de Trabalho."],
                kicker="modo autonomo")

    p += 1
    table_slide(c, p, "Os 4 papeis (subagentes)", ["Papel", "O que faz"], [
        ["Architect", "Planeja, divide em fases paralelas, risk-score e STRIDE. Nao escreve codigo."],
        ["Builder", "Escreve o codigo e os testes da fase (varios rodam em paralelo)."],
        ["Critic", "Revisa seguranca, arquitetura, bugs, supply-chain. Nao escreve codigo."],
        ["QA", "Escreve e roda testes (acceptance, property, destrutivos). So toca em testes."],
    ], [150, W - 96 - 150], kicker="o time que trabalha pra voce")

    p += 1
    section_slide(c, p, "Seguranca e limites (honesto)", [
        "Nunca trabalha na main/master/develop - SEMPRE numa branch de feature.",
        "Nunca reset --hard / push --force / rebase / commit de secrets.",
        "~10 agentes em paralelo por vez; consome bastante cota (sua conta Max ajuda).",
        "Overnight usa bypassPermissions: a defesa e ISOLAMENTO + ORCAMENTO + STOP. Revise antes de mergear.",
        "Interativo precisa da sessao aberta; o overnight roda pelo script .ps1.",
    ], kicker="leia antes de confiar")

    p += 1
    steps_slide(c, p, "Cola rapida",
                [],
                [[
                    "Comecar :  /autodev \"<tarefa>\"",
                    "Continuar: /autodev \"<proxima tarefa>\"        (estado em .agents/)",
                    "Grande  :  /autodev-ultra \"<tarefa>\"",
                    "Overnight: powershell -File ~\\.claude\\autodev\\autodev-night.ps1 -Task \"..\" -RepoPath \"..\"",
                    "Parar noite: criar  <worktree>\\.agents\\STOP",
                    "Resultado: branch autodev/<slug>  +  PDF na Area de Trabalho",
                ]],
                kicker="tudo num lugar so")

    p += 1
    closing_slide(c, p)
    c.save(); return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True)
    a = ap.parse_args(); print("WROTE " + build(a.out))


if __name__ == "__main__":
    main()
