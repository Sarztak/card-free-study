# Running the card-free simulation on your PC

    cd cc
    uv venv .venv && source .venv/bin/activate
    uv pip install numpy==2.5.3 scipy==1.18.1 pytest
    bash run_pc.sh 5          # 5 heavy jobs at once (~1.1 GB each); progress in run_pc.log

Steps: refit (3 worlds side by side) -> gate tests -> layer 3 + layer 4 -> strategy sweep -> layer 4 scoring -> full tests.
It stops at the first failure and says where. Send back the whole `cc` folder (or ref/*.json, ref/rf_*.txt, run_pc.log).
