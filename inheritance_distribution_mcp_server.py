from typing import Dict, Any
from mcp.server.fastmcp import FastMCP
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase import pdfmetrics

# -------------------------
# Conversion Constants
# -------------------------
MARLA_PER_KANAL = 20
SQFT_PER_MARLA = 272.25

# -------------------------
# Helper: Land Conversion (with fractional marla in sq ft)
# -------------------------
def convert_to_kanal_marla_sqft(decimal_kanals: float) -> Dict[str, Any]:
    kanals = int(decimal_kanals)
    decimal_marla = (decimal_kanals - kanals) * MARLA_PER_KANAL
    whole_marlas = int(decimal_marla)
    fractional_marla = decimal_marla - whole_marlas
    total_sqft = (kanals * MARLA_PER_KANAL + whole_marlas + fractional_marla) * SQFT_PER_MARLA
    return {
        "decimal_kanals": round(decimal_kanals, 4),
        "kanals": kanals,
        "marlas": whole_marlas,
        "fractional_marla": round(fractional_marla, 4),
        "square_feet_total": round(total_sqft, 2),
        "square_feet_fractional_marla": round(fractional_marla * SQFT_PER_MARLA, 2),
    }

# -------------------------
# Core Inheritance Calculation
# -------------------------
def calculate_inheritance_shares(
    estate_cash: float,
    land_kanals: float,
    has_spouse: bool,
    num_sons: int,
    num_daughters: int
) -> Dict[str, Any]:

    total_children = num_sons + num_daughters
    result = {"cash": {}, "land": {}}

    # --- CASH SHARES ---
    if has_spouse:
        wife_cash = estate_cash * (1/8 if total_children > 0 else 1/4)
    else:
        wife_cash = 0.0

    remaining_cash = estate_cash - wife_cash
    total_child_parts = num_sons * 2 + num_daughters
    per_part_cash = remaining_cash / total_child_parts if total_child_parts else 0

    result["cash"]["wife"] = round(wife_cash, 2)
    result["cash"]["sons"] = [round(per_part_cash * 2, 2) for _ in range(num_sons)]
    result["cash"]["daughters"] = [round(per_part_cash * 1, 2) for _ in range(num_daughters)]

    # --- LAND SHARES ---
    if has_spouse:
        wife_land_kanals = land_kanals * (1/8 if total_children > 0 else 1/4)
    else:
        wife_land_kanals = 0.0

    remaining_land = land_kanals - wife_land_kanals
    per_part_land_kanals = remaining_land / total_child_parts if total_child_parts else 0

    result["land"]["wife"] = convert_to_kanal_marla_sqft(wife_land_kanals)
    result["land"]["sons"] = [convert_to_kanal_marla_sqft(per_part_land_kanals * 2) for _ in range(num_sons)]
    result["land"]["daughters"] = [convert_to_kanal_marla_sqft(per_part_land_kanals * 1) for _ in range(num_daughters)]
    result["land"]["total"] = convert_to_kanal_marla_sqft(land_kanals)

    return result

# -------------------------
# PDF Generation
# -------------------------
def generate_pdf(data: Dict[str, Any], estate_cash: float, land_kanals: float, filename="inheritance_report.pdf") -> str:
    pdfmetrics.registerFont(UnicodeCIDFont("HeiseiMin-W3"))
    styles = getSampleStyleSheet()
    style = styles["Normal"]
    doc = SimpleDocTemplate(filename, pagesize=A4)
    story = []

    def add(text):
        story.append(Paragraph(text, style))
        story.append(Spacer(1, 12))

    add("<b>Inheritance Distribution Report</b>")
    add(f"Total Cash Estate: Rs {estate_cash:,.0f}")
    add(f"Total Land: {land_kanals} Kanals ({data['land']['total']['square_feet_total']:,.2f} sq ft)")

    add("<b>--- Cash Distribution ---</b>")
    add(f"Wife: Rs {data['cash']['wife']:,.2f}")
    for idx, s in enumerate(data["cash"]["sons"], 1):
        add(f"Son {idx}: Rs {s:,.2f}")
    for idx, d in enumerate(data["cash"]["daughters"], 1):
        add(f"Daughter {idx}: Rs {d:,.2f}")

    add("<b>--- Land Distribution ---</b>")
    wife_land = data['land']['wife']
    add(f"Wife: {wife_land['kanals']} Kanals, {wife_land['marlas']} Marlas + {wife_land['fractional_marla']:.4f} Marla ({wife_land['square_feet_total']:,.2f} sq ft)")

    for idx, s in enumerate(data["land"]["sons"], 1):
        add(f"Son {idx}: {s['kanals']} Kanals, {s['marlas']} Marlas + {s['fractional_marla']:.4f} Marla ({s['square_feet_total']:,.2f} sq ft)")

    for idx, d in enumerate(data["land"]["daughters"], 1):
        add(f"Daughter {idx}: {d['kanals']} Kanals, {d['marlas']} Marlas + {d['fractional_marla']:.4f} Marla ({d['square_feet_total']:,.2f} sq ft)")

    add("<b>Notes:</b> Distribution follows Islamic inheritance rules (Hanafi). Land conversions: 1 Kanal = 20 Marlas, 1 Marla = 272.25 sq ft. Fractional Marla shown in square feet for precise measurement.")
    doc.build(story)
    return filename

# -------------------------
# Initialize FastMCP Server
# -------------------------
mcp = FastMCP(name="InheritanceService", json_response=True)

# -------------------------
# MCP Tool: Calculate & PDF
# -------------------------
@mcp.tool(
    name="calculate_inheritance",
    description="Calculates Islamic inheritance for cash and land, generates PDF report including fractional Marla in sq ft.",
    structured_output=True
)
def calculate_inheritance_tool(
    estate_cash: float,
    land_kanals: float,
    has_spouse: bool,
    num_sons: int,
    num_daughters: int
) -> Dict[str, Any]:

    data = calculate_inheritance_shares(estate_cash, land_kanals, has_spouse, num_sons, num_daughters)
    pdf_file = generate_pdf(data, estate_cash, land_kanals)
    return {"distribution": data, "pdf_file": pdf_file}