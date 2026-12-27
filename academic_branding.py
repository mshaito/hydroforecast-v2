"""Presentation-only academic branding shared by the companion Streamlit apps."""
from base64 import b64encode
from html import escape
from pathlib import Path
import logging

import streamlit as st
from PIL import Image

CSE_DEPARTMENT = "https://www.uta.edu/academics/schools-colleges/engineering/academics/departments/cse"
CIVIL_DEPARTMENT = "https://www.uta.edu/academics/schools-colleges/engineering/academics/departments/civil"
H2I_LAB = "https://www.adnanrajib.com/"
DEVELOPER_PROFILE = "https://sites.google.com/view/mohammad-shaito"
BRAND_DIR = Path(__file__).resolve().parent / "assets" / "branding"
CSE_FILE = "cselogo_black_gray_blue_2007.webp"
CIVIL_FILE = "uta_civil_engineering.png"


def render_linked_brand_logo(filename, label, width, department_url):
    """Keep the full original artwork visible and linked, even in narrow columns."""
    path = BRAND_DIR / filename
    if not path.is_file():
        return
    mime, expected_format = ("image/webp", "WEBP") if path.suffix == ".webp" else ("image/png", "PNG")
    try:
        with Image.open(path) as image:
            if image.format != expected_format or image.width <= 0 or image.height <= 0:
                return
            image.verify()
        encoded_logo = b64encode(path.read_bytes()).decode("ascii")
    except (OSError, ValueError):
        logging.getLogger(__name__).warning("Skipping unavailable branding asset: %s", filename)
        return

    accessible_label = escape(f"{label} website (opens in a new tab)", quote=True)
    # Match the live FPLUC layout, including the border box and native proportions.
    st.markdown(
        f'<a href="{escape(department_url, quote=True)}" target="_blank" rel="noopener noreferrer" '
        f'aria-label="{accessible_label}" title="{accessible_label}" '
        f'style="display:block;box-sizing:border-box;width:100%;max-width:{width + 24}px;'
        f'min-width:0;padding:8px 12px;background:white;border-radius:6px;overflow:visible;">'
        f'<img src="data:{mime};base64,{encoded_logo}" alt="{escape(label, quote=True)}" '
        f'width="{width}" style="display:block;width:100%;max-width:{width}px;height:auto;'
        f'max-height:none;object-fit:contain;margin:0;"></a>',
        unsafe_allow_html=True,
    )


def render_academic_branding(version, authors, source_notebook):
    """Credit the developer's background separately from original research authorship."""
    developer_col, research_col = st.columns(2, vertical_alignment="top")
    with developer_col:
        st.markdown(
            "**Streamlit application · Software development**  \n"
            f"Developed by [Mohammad Shaito, Ph.D.]({DEVELOPER_PROFILE}) · Version {version}  \n"
            "PhD alumnus, Department of Computer Science and Engineering (CSE@UTA), "
            "The University of Texas at Arlington."
        )
        render_linked_brand_logo(CSE_FILE, "UTA Department of Computer Science and Engineering", 220, CSE_DEPARTMENT)
    with research_col:
        st.markdown(
            "**Original research tool**  \n"
            f"{authors} · Hydrology and Hydroinformatics Innovation (H2I) Lab  \n"
            "Department of Civil Engineering, The University of Texas at Arlington  \n"
            f"[Original notebook]({source_notebook}) · [H2I Lab]({H2I_LAB})"
        )
        render_linked_brand_logo(CIVIL_FILE, "UTA Department of Civil Engineering", 300, CIVIL_DEPARTMENT)
    st.caption("Academic background and original research affiliations are credited; this Streamlit adaptation is not presented as an official UTA product.")
