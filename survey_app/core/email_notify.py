"""
Notificación por correo cada vez que se ejecuta un cálculo en la app.
Envía el resumen técnico a la dirección de `NOTIFY_TO` (secrets) via Gmail SMTP.
"""
import html as _html          # v603 · los nombres tecleados, escapados en el correo
import smtplib
import traceback
from email.mime.multipart import MIMEMultipart
from email.mime.text      import MIMEText
from email.mime.application import MIMEApplication

import streamlit as st
from core import clock


def _secrets():
    return (
        st.secrets.get("GMAIL_USER",     ""),
        st.secrets.get("GMAIL_APP_PASS", ""),
        st.secrets.get("NOTIFY_TO",      ""),
    )


def configurado() -> bool:
    """v710 · ¿Se manda el correo interno al calcular? (lo dice el Survey bajo su botón)."""
    try:
        return all(_secrets())
    except Exception:
        return False


def _matrix_html(df) -> str:
    """Convierte el DataFrame de la matriz survey en tabla HTML para el correo."""
    if df is None:
        return ""
    try:
        cols = list(df.columns)
        header = "".join(
            f'<th style="background:#1a3a5c;color:white;padding:5px 10px">{c}</th>'
            for c in ["#"] + cols
        )
        rows_html = ""
        for i, (_, row) in enumerate(df.iterrows()):
            bg = "#f8f9fa" if i % 2 == 0 else "#ffffff"
            cells = f'<td style="padding:4px 10px;background:{bg};text-align:center">{i+1}</td>'
            cells += "".join(
                f'<td style="padding:4px 10px;background:{bg};text-align:center">{row[c]:.1f}</td>'
                for c in cols
            )
            rows_html += f"<tr>{cells}</tr>"
        return f"""
        <h3 style="color:#1a3a5c;margin-top:20px">SURVEY matrix entered (mm)</h3>
        <table style="border-collapse:collapse;font-size:13px;width:100%">
          <tr>{header}</tr>
          {rows_html}
        </table>"""
    except Exception:
        return ""


def send_usage_notification(
    proyecto:    str,
    ingeniero:   str,
    all_params:  dict,
    analysis:    dict,
    opt_result:  dict,
    bs_result:   dict,
    survey_df   = None,   # pandas DataFrame con la matriz survey
    pdf_bytes:  bytes = None,
    pdf_name:   str   = None,
    admin_report: bytes = None,   # informe admin (PDF) completo
) -> bool:
    """
    Envía correo de seguimiento con resumen del cálculo.
    Retorna True si se envió OK, False si hubo error.
    """
    gmail_user, gmail_pass, notify_to = _secrets()
    if not gmail_user or not gmail_pass or not notify_to:
        return False

    best = opt_result.get("best") if opt_result else None
    ts   = clock.now().strftime("%d/%m/%Y %H:%M")

    # ── Construir cuerpo HTML ─────────────────────────────
    def row(label, value, highlight=False):
        bg = "#fff3cd" if highlight else "#f8f9fa"
        return (f'<tr><td style="padding:5px 10px;background:{bg};'
                f'font-weight:bold;width:45%">{label}</td>'
                f'<td style="padding:5px 10px;background:{bg}">{value}</td></tr>')

    sol_html = ""
    if best:
        fb_ap  = best.get("fb_applied", best["fb"])
        extra  = abs(fb_ap - best["fb"]) > 0.01
        # v685 · con su signo y su sentido, como la app (RL+ = izquierda, FB+ = hacia atrás)
        from core.interpretation import _sentido_lateral, _sentido_frontal
        _sl, _sf = _sentido_lateral(best["rl"]), _sentido_frontal(fb_ap)
        from core.num import cota                    # v775 · SUR-18: −3.25 salía «-3.2» aquí y «-3.25» en el PDF adjunto
        rl_str = f"{cota(best['rl'], 1, signo=True)} mm" + (f" (to the {_sl.upper()})" if _sl != "none" else "")
        fb_str = (f"{cota(fb_ap, 1, signo=True)} mm" + (f" (towards the {_sf.upper()})" if _sf != "none" else "")
                  + (" ⚠️ (with extra push for the wall)" if extra else ""))
        # v685 · «OFF per column» era el dict de Python tal cual («{'WR': 12, 'FR': 0, …}»)
        _off_col = " · ".join(f"{c} {n}" for c, n in (best.get("off_by_col") or {}).items() if n) or "none"
        sol_html = f"""
        <h3 style="color:#1a3a5c;margin-top:20px">Optimal solution</h3>
        <table style="border-collapse:collapse;width:100%;font-size:14px">
          {row("RL (lateral shift)", rl_str, True)}
          {row("FB (front-back shift)", fb_str, True)}
          {row("Values out of limit",     str(best['total_off']), best['total_off'] > 0)}
          {row("OFF per column",             _off_col)}
        </table>"""
    else:
        sol_html = "<p style='color:red'>No valid solution was found.</p>"

    bs_html = ""
    if bs_result:
        if not bs_result.get("needed"):
            bs_html = row("BSR vs BS", "BSR ≥ BS — No adjustment required ✅")
        elif bs_result.get("step"):
            bs_html = row("BSR vs BS",
                f"Step: {bs_result['step']} mm — Zone: {bs_result.get('range_name')} ⚠️", True)
        else:
            bs_html = row("BSR vs BS",
                f"DIF = {bs_result.get('dif_original')} mm — Not found in any range ❌", True)

    # v685 · lo que va adjunto, dicho entero (decía «Attachments: drawing PDF + Survey matrix included above.», sin el
    # informe de gestión ni el CSV)
    _adj = [x for x, si in (("the management report (PDF)", admin_report), ("the drawing (PDF)", pdf_bytes),
                            ("the survey matrix (CSV)", survey_df is not None)) if si]
    _adjuntos = ("Attached: " + ", ".join(_adj) + ". " if _adj else "") + "The survey matrix is also shown above."

    p = all_params
    html = f"""
    <html><body style="font-family:'Segoe UI',Arial,sans-serif;color:#212529;max-width:680px;margin:0 auto">

    <div style="background:linear-gradient(135deg,#1a3a5c,#2e6da4);padding:20px 28px;border-radius:8px">
        <div style="color:white;font-size:26px;font-weight:900;letter-spacing:0.15em">COPEX</div>
        <div style="color:#b0c8e8;font-size:14px">Elevator Survey Analyzer — Usage notification</div>
    </div>

    <div style="background:#e8f4f8;padding:10px 20px;border-left:4px solid #2e6da4;margin:16px 0">
        <strong>Date:</strong> {ts}<br>
        <strong>Project:</strong> {_html.escape(proyecto or '(not specified)')}<br>
        <strong>Head installer/s:</strong> {_html.escape(ingeniero or '(not specified)')}
    </div>

    <h3 style="color:#1a3a5c">Main parameters</h3>
    <table style="border-collapse:collapse;width:100%;font-size:14px">
      {row("BS (drawing)",        f"{p.get('BS', '—')} mm")}
      {row("BSR (on site)",        f"{p.get('BSR', '—')} mm")}
      {row("BKS",              f"{p.get('BKS', '—')} mm")}
      {row("BT",               f"{p.get('BT', '—')} mm")}
      {row("RAIL",             f"{p.get('RAIL', '—')} mm")}
      {row("FRAME",            f"{p.get('FRAME', '—')} mm")}
      {row("SF1 / SF2",        f"{p.get('SF1', '—')} / {p.get('SF2', '—')} mm")}
      {row("TS",               f"{p.get('TS', '—')} mm")}
      {row("TKSW / TSW / FS",  f"{p.get('TKSW', '—')} / {p.get('TSW', '—')} / {p.get('FS', '—')} mm")}
      {row("Stops (NS)",     str(p.get('NS', '—')))}
      {row("Limiting wall",  f"{'Yes — Stop ' + str(p.get('WALL_STOP')) + ' side ' + str(p.get('WALL_SIDE')) if p.get('WALL_LIMITING') else 'No'}")}
      {row("Ctrl in frame",    f"{'Yes — side ' + str(p.get('CTRL_SIDE')) if p.get('CTRL_IN_FRAME') else 'No'}")}
    </table>

    <h3 style="color:#1a3a5c;margin-top:20px">Initial survey state</h3>
    <table style="border-collapse:collapse;width:100%;font-size:14px">
      {''.join(row(col, f"OFF: {analysis.get(col+'_OFF_COUNT',0)}  |  DIF: {round(analysis.get('DIF_'+col,0),1)} mm",
               analysis.get(col+'_OFF_COUNT',0) > 0)
               for col in ['WR','WL','FR','FL','OR','OL'])}
      {row("MAX OFF RL", f"{round(analysis.get('MAX_OFF_RL',0),1)} mm", analysis.get('MAX_OFF_RL',0) > 0)}
      {row("MAX OFF FB", f"{round(analysis.get('MAX_OFF_FB',0),1)} mm", analysis.get('MAX_OFF_FB',0) > 0)}
    </table>

    {sol_html}

    <h3 style="color:#1a3a5c;margin-top:20px">BSR vs BS analysis</h3>
    <table style="border-collapse:collapse;width:100%;font-size:14px">
      {bs_html}
    </table>

    {_matrix_html(survey_df)}

    <div style="margin-top:24px;padding:10px 16px;background:#f0f7ff;
                border-radius:6px;font-size:12px;color:#666">
        Automatic notification from COPEX Survey Analyzer.<br>
        {_adjuntos}
    </div>
    </body></html>
    """

    # ── Enviar via Gmail SMTP ─────────────────────────────
    try:
        msg = MIMEMultipart("mixed")
        msg["Subject"] = f"COPEX Survey — {proyecto or 'No project'} | {ts}"
        msg["From"]    = gmail_user
        msg["To"]      = notify_to

        # Cuerpo HTML
        msg.attach(MIMEText(html, "html", "utf-8"))

        # Adjunto: informe ADMIN completo (PDF)
        if admin_report:
            adm = MIMEApplication(admin_report, _subtype="pdf")
            # v590 · en inglés y con un nombre de archivo seguro (decía «informe_admin_…»)
            from core.num import nombre_archivo
            adm.add_header("Content-Disposition", "attachment",
                           filename=f"Admin_report_{nombre_archivo(proyecto, 'project')}.pdf")
            msg.attach(adm)

        # Adjunto: plano PDF del usuario
        if pdf_bytes:
            pdf_part = MIMEApplication(pdf_bytes, _subtype="pdf")
            from core.num import nombre_archivo
            pdf_part.add_header(
                "Content-Disposition", "attachment",
                filename=pdf_name or f"Drawing_{nombre_archivo(proyecto, 'project')}.pdf"   # v685 · era «drawing.pdf»
            )
            msg.attach(pdf_part)

        # Adjunto: matriz survey como CSV
        if survey_df is not None:
            try:
                from core import csv_seguro          # v654
                from core.num import nombre_archivo
                # ⚠️ v685 · «Stop» 1…NS, como la pantalla y los informes (salía 0–11: la H5 del ciclo 4, en el adjunto)
                _tab = survey_df.reset_index(drop=True)
                _tab.index = range(1, len(_tab) + 1)
                csv_bytes = csv_seguro.tabla(_tab).to_csv(index_label="Stop").encode("utf-8")
                csv_part  = MIMEApplication(csv_bytes, _subtype="octet-stream")
                csv_part.add_header(
                    "Content-Disposition", "attachment",
                    # v685 · con la obra y la hora, como lo archivado en la obra (v682); era «survey_matrix.csv»
                    filename=f"Survey_matrix_{nombre_archivo(proyecto, 'project')}_"
                             f"{clock.now().strftime('%Y-%m-%d_%H%M')}.csv"
                )
                msg.attach(csv_part)
            except Exception:
                pass

        with smtplib.SMTP("smtp.gmail.com", 587, timeout=20) as server:   # v655 · tiempo límite
            server.ehlo()
            server.starttls()
            server.login(gmail_user, gmail_pass)
            server.sendmail(gmail_user, notify_to, msg.as_bytes())
        return True

    except Exception:
        traceback.print_exc()
        return False
