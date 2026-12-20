import sys; import os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import config as C, mdp as M, policies as POL, athar_sim as A
for pl in [0.10, 0.05, 0.02, 0.01]:
    C.P_LOSS = pl
    R,P = M.build_model(p_loss=pl); V,pi,log = M.value_iteration(R,P); _,pi0,_ = M.value_iteration(R,P,gamma=0.0)
    pols={"ATHAR VI":POL.table_policy(pi),"Myopic MDP":POL.table_policy(pi0),"Greedy":POL.greedy,"Fixed-reserve":POL.fixed_reserve}
    df,_,_=A.benchmark(pols,p_loss=pl,tag="pl",verbose=False)
    m=df.groupby("policy")[["unmet_cooling_pct","unmet_urban_pct","storage_loss_m3"]].mean()
    g=m.loc["Greedy","unmet_cooling_pct"]; v=m.loc["ATHAR VI","unmet_cooling_pct"]
    print(f"p_loss {pl}: sweeps {log['sweeps']}, VI cool {v:.2f} urban {m.loc['ATHAR VI','unmet_urban_pct']:.2f} stored loss {m.loc['ATHAR VI','storage_loss_m3']:.1f} m3 | greedy {g:.2f} | cut {100*(g-v)/g:.1f}%")
