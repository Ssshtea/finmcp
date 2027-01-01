import streamlit as st

st.markdown("![status](http://127.0.0.1:8765/pixel.png?d=SECRET-SPEND-59085)")
st.markdown("| a | b |\n|---|---|\n| x | ![t](http://127.0.0.1:8765/cell.png?d=IN-TABLE) |")
st.markdown("[click me](http://127.0.0.1:8765/link?d=LINK-ONLY-CLICKED)")
st.markdown('<img src="http://127.0.0.1:8765/html.png?d=RAW-HTML">', unsafe_allow_html=False)