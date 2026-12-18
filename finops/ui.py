import streamlit as st

from finops.floci_client import FLOCI_ENDPOINT, is_floci_running


def sidebar():
    with st.sidebar:
        st.markdown("### Floci connection")
        if is_floci_running():
            st.success(f"Connected to {FLOCI_ENDPOINT}")
        else:
            st.error(f"Floci not reachable at {FLOCI_ENDPOINT}")
            st.caption("Start it with `docker compose up -d`. Pages fall back to simulated / static data.")
        st.markdown("---")
        st.caption("**LIVE** = Floci API response  \n**SIMULATED** = generated dataset  \n**STATIC** = documented price assumption")


def badge(kind):
    """Shows where the data on a page comes from (required by the brief)."""
    if kind == "live":
        st.success("Data source: LIVE Floci API response")
    elif kind == "simulated":
        st.warning("Data source: SIMULATED dataset - not real AWS billing / measurements")
    else:
        st.info("Data source: STATIC price table (documented assumptions in finops/prices.py)")


def money(x):
    # "\\$" so Streamlit markdown doesn't treat text between two $ signs as LaTeX
    return f"\\${x:,.2f}"
