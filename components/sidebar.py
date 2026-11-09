"""Sidebar branding and the synthetic-data notice."""
from __future__ import annotations

import html

import streamlit as st

import config


def render() -> None:
    with st.sidebar:
        st.markdown(
            '<div class="brand">Clinical AI<br>Bias Audit</div>'
            '<div class="brand-rule"></div>'
            f'<div class="brand-sub">{html.escape(config.APP_SUBTITLE)}</div>',
            unsafe_allow_html=True,
        )
