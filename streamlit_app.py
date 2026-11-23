"""Web app for one home financing scenario.

Run from the repo root: `uv run streamlit run streamlit_app.py`.
Streamlit reruns this script from the top on every user interaction.
"""

import streamlit as st

from dk_home_financing import Config, calc_results, plot

st.title("Danish home financing")

results = calc_results(Config())
if results is None:
    st.error(
        "Not affordable: the cash does not cover the down payment and fees."
    )
    st.stop()

st.pyplot(plot(results))
