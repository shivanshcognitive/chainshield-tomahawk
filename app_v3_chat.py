"""v3 dashboard plus the Ask ChainShield chat bubble. Run: streamlit run app_v3_chat.py --server.address 127.0.0.1 -- --local-review"""
import os
for _name, _value in (('OMP_NUM_THREADS', '1'), ('MKL_NUM_THREADS', '1'), ('TOKENIZERS_PARALLELISM', 'false')):
    os.environ.setdefault(_name, _value)

from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'src'))

import streamlit as st
from chainshield.dashboard.v3.app import main, get_runtime
from chainshield.chat.widget import render

if __name__ == '__main__':
    main(ROOT)
    try:
        render(get_runtime(str(ROOT)), ROOT)
    except Exception:
        st.caption('Ask ChainShield is unavailable.')
