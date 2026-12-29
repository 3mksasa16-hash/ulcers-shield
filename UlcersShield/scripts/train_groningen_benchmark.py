"""Groningen sitting-mat benchmark with fixed subject holdout and 1 Hz bins."""
from __future__ import annotations

import csv
import json
import re
from collections import Counter, deque
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.ensemble import (ExtraTreesClassifier, HistGradientBoostingClassifier,
                              RandomForestClassifier)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score,
    classification_report, confusion_matrix, f1_score, precision_recall_curve)
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler, label_binarize

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/external/groningen_sitting"
OUT = ROOT / "docs/groningen_results"
CLASSES = ["LOW", "MEDIUM", "HIGH", "EMERGENCY"]
TEST_IDS = ["SB_C175D80", "SB_C477R62"]
V3_FEATURES = ["sensor_1","sensor_2","sensor_3","sensor_4","temperature","humidity","pressure_mean","pressure_max","pressure_min","pressure_range","pressure_variance","pressure_std","pressure_imbalance","pressure_distribution","hotspot_count","center_estimate","horizontal_gradient","vertical_gradient","pressure_change_rate","pressure_duration","time_above_elevated","time_above_high","temperature_change_rate","rolling_mean","rolling_max","rolling_variance","temperature_available","humidity_available","temporal_support_seconds","window_sample_count"]
EXTRA_FEATURES = ["p1_share","p2_share","p3_share","p4_share","pressure_asymmetry","pressure_concentration"] + [f"{metric}_{stat}_{window}s" for window in (30,60,120,300) for metric in ("pressure_asymmetry","pressure_concentration","cop_x","cop_y") for stat in ("mean","std")] + ["stillness_duration_seconds","rolling_motion_30s","rolling_motion_120s","rolling_motion_300s","sustained_localized_load_seconds"]
FEATURES = V3_FEATURES + EXTRA_FEATURES

def csv_reader(path):
    f=path.open("r",encoding="utf-8-sig",newline="")
    sample=f.read(4096);f.seek(0)
    return f,csv.reader(f,delimiter=";" if sample.count(";")>sample.count(",") else ",")

def participant(path):
    m=re.search(r"(SB_[A-Z0-9]+)_d(\d+)",path.name)
    return (m.group(1),"d"+m.group(2)) if m else (None,None)

def clock_seconds(name,label=False):
    pat=r"_(\d{2})-(\d{2})-(\d{2})_pt" if label else r"_(\d{4})(?:_adjusted)?\.csv$"
    m=re.search(pat,name)
    if not m:return None
    return int(m[1])*3600+int(m[2])*60+int(m[3]) if label else int(m[1][:2])*3600+int(m[1][2:])*60

def parse_time(value):
    try:
        h,m,s=value.strip().split(":")
        return int(h)*3600+int(m)*60+float(s)
    except (ValueError,AttributeError):return None

def pressure_paths():
    return sorted(p for p in DATA.glob("SB_*.csv") if not p.name.startswith("Label_"))

def posture_files(pid,day):
    return sorted(DATA.glob(f"Label_{pid}_{day}_*_pt*_*.csv"))

def labels_for_pressure(path,all_paths):
    pid,day=participant(path);start=clock_seconds(path.name)
    starts=sorted(clock_seconds(p.name) for p in all_paths if participant(p)==(pid,day) and clock_seconds(p.name) is not None)
    next_start=min((t for t in starts if start is not None and t>start),default=86400)
    picked=[]
    for lab in posture_files(pid,day):
        lt=clock_seconds(lab.name,True)
        if lt is not None and start is not None and start-3*3600<=lt<next_start:picked.append(lab)
    return picked

def read_annotations(paths,pressure_clock):
    events=[];coverage=[]
    for path in paths:
        f,reader=csv_reader(path)
        with f:rows=list(reader)
        if not rows:continue
        state=[""]*6
        label_clock=clock_seconds(path.name,True)
        offset=label_clock-pressure_clock if label_clock is not None and pressure_clock is not None else 0
        last_time=None
        for row in rows[3:]:
            if not row:continue
            t=parse_time(row[0])
            if t is None:continue
            t+=offset;last_time=t
            for i,value in enumerate(row[1:7]):
                if i<len(state) and value.strip():state[i]=value.strip().lower()
            if any(state):events.append((t,tuple(state)))
        if last_time is not None:coverage.append((offset,last_time))
    events.sort(key=lambda x:x[0]);dedup=[]
    for event in events:
        if dedup and dedup[-1][0]==event[0]:dedup[-1]=event
        else:dedup.append(event)
    return dedup,coverage

def state_at(events,t,coverage):
    if not any(a<=t<=b for a,b in coverage):return None
    i=np.searchsorted([e[0] for e in events],t,side="right")-1
    return events[i][1] if i>=0 else None

def pressure_iter(path):
    f,reader=csv_reader(path);offset=0.;prev=None
    with f:
        next(reader)
        for row in reader:
            if len(row)<258:continue
            try:
                raw=float(row[1])
                if prev is not None and raw<prev and prev-raw>36000:offset+=86400
                t=raw+offset;prev=raw
                mat=np.asarray(row[2:258],dtype=np.float32).reshape(16,16)
            except (ValueError,TypeError):continue
            yield t,mat

def resample_1hz(path,all_paths):
    """Mean pressure matrix and modal annotation state in each integer-second bin."""
    pid,day=participant(path)
    events,coverage=read_annotations(labels_for_pressure(path,all_paths),clock_seconds(path.name))
    bins=[];active_sec=None;total=None;count=0;labels=[];raw_count=0;first=last=None
    def flush(sec,acc,n,label_states):
        if sec is None:return
        # Select the modal carried-forward annotation across source frames in the bin.
        label=Counter(label_states).most_common(1)[0][0] if label_states else None
        bins.append((sec,acc/n,label))
    for t,mat in pressure_iter(path):
        sec=int(np.floor(t))
        if first is None:first=t
        last=t;raw_count+=1
        if active_sec is None:active_sec=sec;total=np.zeros((16,16),dtype=np.float64)
        if sec!=active_sec:
            flush(active_sec,total,count,labels)
            active_sec=sec;total=np.zeros((16,16),dtype=np.float64);count=0;labels=[]
        total+=mat;count+=1
        label=state_at(events,t-first,coverage)
        if label is not None:labels.append(label)
    flush(active_sec,total,count,labels)
    return {"participant_id":pid,"day_tag":day,"bins":bins,"raw_frame_count":raw_count,"first_time":first,"last_time":last,"raw_rate_hz":raw_count/(last-first) if first is not None and last is not None and last>first else None,"resampled_bin_count":len(bins),"label_files":[p.name for p in labels_for_pressure(path,all_paths)]}

def raw_quadrants(mat,ceiling):
    """Return the four quadrant pressure aggregates without saturating them."""
    return np.array([np.percentile(mat[:8,:8],90),np.percentile(mat[:8,8:],90),
        np.percentile(mat[8:,:8],90),np.percentile(mat[8:,8:],90)],dtype=float)/ceiling

def quadrants(mat,ceiling):
    """Preserve v3's clipped normalized sensor inputs."""
    return np.clip(raw_quadrants(mat,ceiling),0,1)

def spatial_metrics(q):
    mean=float(np.mean(q));mx=float(np.max(q));mn=float(np.min(q))
    asym=(mx-mn)/max(mean,1e-9)
    concentration=mx/max(float(np.sum(q)),1e-9)
    return float(asym),float(concentration)

def neutral_posture(state):
    return bool(state and len(state)>=6 and state[0]=="s" and state[1]=="c" and state[2]=="s" and state[3]=="n" and state[4]=="s" and state[5] in ("","s"))

def risk_label(state,duration,asym,concentration,thresholds):
    if state is None:return None
    if neutral_posture(state):return "LOW"
    # Sustained risk is only present while this same non-neutral posture and
    # localized loading co-occur. Balanced loading therefore cannot become HIGH.
    localized=asym>=thresholds["asymmetry_median"] or concentration>=thresholds["concentration_median"]
    if not localized or duration<45:return "LOW"
    if duration<120:return "MEDIUM"
    if duration>=210 and asym>=thresholds["asymmetry_p75"] and concentration>=thresholds["concentration_p75"]:return "EMERGENCY"
    return "HIGH"

def training_stats(timelines,participant_ids):
    """Fit normalization and relative pressure cutoffs on the supplied subjects only."""
    mats=[mat for tl in timelines if tl["participant_id"] in participant_ids for _,mat,_ in tl["bins"]]
    if not mats:raise RuntimeError(f"No training pressure bins for {sorted(participant_ids)}")
    ceiling=float(np.percentile(np.concatenate([m.ravel() for m in mats]),99))
    if ceiling<=0:ceiling=1.
    asymmetry=[];concentration=[]
    for mat in mats:
        a,c=spatial_metrics(raw_quadrants(mat,ceiling));asymmetry.append(a);concentration.append(c)
    thresholds={"asymmetry_median":float(np.percentile(asymmetry,50)),
        "asymmetry_p75":float(np.percentile(asymmetry,75)),
        "concentration_median":float(np.percentile(concentration,50)),
        "concentration_p75":float(np.percentile(concentration,75))}
    return ceiling,thresholds

def model_candidates():
    """Return fresh estimators so every CV fold fits its own preprocessing."""
    return {
      "RandomForestClassifier":Pipeline([("imputer",SimpleImputer(strategy="median")),
        ("clf",RandomForestClassifier(n_estimators=100,max_depth=10,min_samples_leaf=5,
            max_features="sqrt",class_weight="balanced",random_state=42,n_jobs=-1))]),
      "ExtraTreesClassifier":Pipeline([("imputer",SimpleImputer(strategy="median")),
        ("clf",ExtraTreesClassifier(n_estimators=100,max_depth=12,min_samples_leaf=5,
            max_features="sqrt",class_weight="balanced",random_state=42,n_jobs=-1))]),
      "HistGradientBoostingClassifier":HistGradientBoostingClassifier(max_depth=6,max_iter=150,
        learning_rate=.06,min_samples_leaf=20,class_weight="balanced",random_state=42),
      "LogisticRegression":Pipeline([("imputer",SimpleImputer(strategy="median")),
        ("scaler",StandardScaler()),
        ("clf",LogisticRegression(C=.5,class_weight="balanced",max_iter=1000,random_state=42))]),
    }

def make_features(timeline,ceiling,thresholds):
    pid=timeline["participant_id"]
    rows=[];history=deque();prev_state=None;hold_start=None;prev_t=None;prev_mean=None;episode_start=None
    stillness=localized_run=localized_posture_run=0.
    anchor_x=np.array([0.,1.,0.,1.]);anchor_y=np.array([0.,0.,1.,1.])
    for t,mat,state in timeline["bins"]:
        if prev_t is None or t-prev_t!=1:
            history.clear();episode_start=None;hold_start=t;stillness=localized_run=localized_posture_run=0.
        elif state!=prev_state:hold_start=t
        duration=max(1.,t-(hold_start if hold_start is not None else t)+1.)
        q=quadrants(mat,ceiling);p=raw_quadrants(mat,ceiling)
        asym,concentration=spatial_metrics(p)
        shares=p/max(float(np.sum(p)),1e-9)
        cop_x=float(shares@anchor_x);cop_y=float(shares@anchor_y)
        if history:
            delta_share=np.abs(shares-history[-1]["shares"])
            delta_cop=float(np.hypot(cop_x-history[-1]["cop_x"],cop_y-history[-1]["cop_y"]))
            is_still=bool(np.max(delta_share)<.03 and delta_cop<.05)
            motion=float(np.sum(delta_share))
            stillness=min(300.,stillness+1.) if is_still else 0.
        else:
            motion=0.;stillness=0.
        localized=asym>=thresholds["asymmetry_median"] or concentration>=thresholds["concentration_median"]
        localized_run=min(300.,localized_run+1.) if localized else 0.
        non_neutral=state is not None and not neutral_posture(state)
        if non_neutral and localized and (prev_t is None or t-prev_t==1) and state==prev_state:
            localized_posture_run=min(300.,localized_posture_run+1.)
        elif non_neutral and localized:
            localized_posture_run=1.
        else:
            localized_posture_run=0.
        label=risk_label(state,localized_posture_run,asym,concentration,thresholds)
        cutoff=t-299
        while history and history[0]["t"]<cutoff:history.popleft()
        m=float(np.mean(q));mx=float(np.max(q));mn=float(np.min(q));var=float(np.var(q));std=float(np.sqrt(var))
        dt=t-prev_t if prev_t is not None else None
        rate=(m-prev_mean)/dt if dt and 0<dt<=30 and prev_mean is not None else np.nan
        if mx>=.65:
            if not history or np.max(history[-1]["q"])<.65:episode_start=t
            pressure_duration=float(t-episode_start) if episode_start is not None else 0.
        else:episode_start=None;pressure_duration=0.
        current={"t":t,"q":q,"shares":shares,"asym":asym,"concentration":concentration,"cop_x":cop_x,"cop_y":cop_y,"motion":motion}
        sequence=[*history,current]
        q_history=np.asarray([item["q"] for item in sequence],dtype=float)
        qmax_history=np.max(q_history,axis=1)
        means=np.mean(q_history,axis=1)
        if len(sequence)>1:
            support=float(len(sequence)-1)
            elevated=float(np.count_nonzero((qmax_history[:-1]>=.65)&(qmax_history[1:]>=.65)))
            high=float(np.count_nonzero((qmax_history[:-1]>=.80)&(qmax_history[1:]>=.80)))
        else:support=elevated=high=0.
        v3=[*q,np.nan,np.nan,m,mx,mn,mx-mn,var,std,mx-mn,std,float(np.sum(q>=.8)),m,abs((q[0]+q[2]-q[1]-q[3])/2),abs((q[0]+q[1]-q[2]-q[3])/2),rate,pressure_duration,elevated,high,np.nan,float(np.mean(means)),float(np.max(qmax_history)),float(np.var(means)),0.,0.,float(support),float(len(sequence))]
        extra=[*shares,float(asym),float(concentration)]
        metric_history={
            "pressure_asymmetry":np.fromiter((item["asym"] for item in sequence),dtype=float,count=len(sequence)),
            "pressure_concentration":np.fromiter((item["concentration"] for item in sequence),dtype=float,count=len(sequence)),
            "cop_x":np.fromiter((item["cop_x"] for item in sequence),dtype=float,count=len(sequence)),
            "cop_y":np.fromiter((item["cop_y"] for item in sequence),dtype=float,count=len(sequence))}
        for window in (30,60,120,300):
            start_index=max(0,len(sequence)-window)
            for metric in ("pressure_asymmetry","pressure_concentration","cop_x","cop_y"):
                values=metric_history[metric][start_index:]
                extra.extend([float(np.mean(values)),float(np.std(values))])
        motion_seq=np.fromiter((item["motion"] for item in sequence),dtype=float,count=len(sequence))
        extra.extend([float(stillness),float(np.mean(motion_seq[-30:])),float(np.mean(motion_seq[-120:])),float(np.mean(motion_seq[-300:])),float(localized_run)])
        f=v3+extra
        if len(f)!=len(FEATURES):raise RuntimeError(f"Feature schema mismatch: {len(f)} != {len(FEATURES)}")
        if label is not None:
            rows.append((f,label,pid,state,duration,asym,concentration))
        history.append({k:(v.copy() if isinstance(v,np.ndarray) else v) for k,v in current.items()})
        prev_t=t;prev_state=state;prev_mean=m
    return rows

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    paths=pressure_paths();people=sorted({participant(p)[0] for p in paths})
    if len(people)!=7:raise RuntimeError(f"Expected seven participants, found {people}")
    if set(TEST_IDS)-set(people):raise RuntimeError("Fixed test IDs are missing")
    train_ids=sorted(set(people)-set(TEST_IDS));all_paths=paths
    if len(train_ids)!=5 or set(train_ids)&set(TEST_IDS):raise RuntimeError("Expected a strict 5/2 participant split")

    timelines=[];details=[]
    for path in paths:
        print("Resampling",path.name,flush=True)
        tl=resample_1hz(path,all_paths);tl["path"]=path;tl["all_paths"]=all_paths;tl["pressure_clock"]=clock_seconds(path.name)
        timelines.append(tl)
        tvals=[b[0] for b in tl["bins"]];steps=np.diff(tvals)
        details.append({"file":path.name,"participant_id":tl["participant_id"],"day_tag":tl["day_tag"],
            "raw_frame_count":tl["raw_frame_count"],"resampled_1hz_bin_count":tl["resampled_bin_count"],
            "timestamp_step_median_seconds":float(np.median(steps)) if len(steps) else None,
            "estimated_raw_sampling_rate_hz":tl["raw_rate_hz"],"resampled_sampling_rate_hz":1.0,
            "label_files":tl["label_files"]})

    # GroupKFold runs on participant IDs. Each fold gets independently fitted
    # normalization and pressure cutoffs before its subjects are featurized.
    candidate_names=tuple(model_candidates())
    cv_results={name:{"fold_accuracy":[],"fold_macro_f1":[],"fold_validation_participant_ids":[]} for name in candidate_names}
    cv=GroupKFold(n_splits=5)
    for fold,(tr_idx,va_idx) in enumerate(cv.split(np.asarray(train_ids),groups=np.asarray(train_ids)),1):
        fold_train_ids={train_ids[i] for i in tr_idx};fold_valid_ids={train_ids[i] for i in va_idx}
        if fold_train_ids&fold_valid_ids:raise RuntimeError("Participant leakage in GroupKFold")
        fold_ceiling,fold_thresholds=training_stats(timelines,fold_train_ids)
        fold_records=[]
        for tl in timelines:
            if tl["participant_id"] in fold_train_ids|fold_valid_ids:
                rows=make_features(tl,fold_ceiling,fold_thresholds)
                fold_records.extend(rows)
        train_rows=[r for r in fold_records if r[2] in fold_train_ids]
        valid_rows=[r for r in fold_records if r[2] in fold_valid_ids]
        if not train_rows or not valid_rows:raise RuntimeError(f"Empty GroupKFold data in fold {fold}")
        Xfold=np.asarray([r[0] for r in train_rows],float);yfold=np.asarray([r[1] for r in train_rows])
        Xvalid=np.asarray([r[0] for r in valid_rows],float);yvalid=np.asarray([r[1] for r in valid_rows])
        for name in candidate_names:
            model=model_candidates()[name]
            model.fit(Xfold,yfold);pred_cv=model.predict(Xvalid)
            fold_acc=float(accuracy_score(yvalid,pred_cv))
            fold_f1=float(f1_score(yvalid,pred_cv,labels=CLASSES,average="macro",zero_division=0))
            cv_results[name]["fold_accuracy"].append(fold_acc)
            cv_results[name]["fold_macro_f1"].append(fold_f1)
            cv_results[name]["fold_validation_participant_ids"].append(sorted(fold_valid_ids))
            print(f"CV {name}: fold {fold}/5 held out {','.join(sorted(fold_valid_ids))}; macro-F1={fold_f1:.4f}, accuracy={fold_acc:.4f}",flush=True)
        del fold_records,train_rows,valid_rows,Xfold,yfold,Xvalid,yvalid
    results={}
    for name,values in cv_results.items():
        acc=values["fold_accuracy"];f1=values["fold_macro_f1"]
        results[name]={**values,"mean_accuracy":float(np.mean(acc)),"std_accuracy":float(np.std(acc)),
            "mean_macro_f1":float(np.mean(f1)),"std_macro_f1":float(np.std(f1))}
    selected=max(results,key=lambda name:(results[name]["mean_macro_f1"],results[name]["mean_accuracy"]))
    print(f"Selected model by GroupKFold macro-F1: {selected}",flush=True)

    # Freeze final preprocessing on all five training subjects; evaluate the two
    # fixed test subjects once, after model selection is complete.
    ceiling,thresholds=training_stats(timelines,set(train_ids))
    records=[]
    for tl in timelines:
        records.extend(make_features(tl,ceiling,thresholds))
    groups=np.asarray([r[2] for r in records]);y=np.asarray([r[1] for r in records])
    train=np.isin(groups,train_ids);test=np.isin(groups,TEST_IDS)
    if set(groups[train])!=set(train_ids) or set(groups[test])!=set(TEST_IDS):
        raise RuntimeError("Unexpected participant membership in final split")
    Xtr=np.asarray([r[0] for r in records if r[2] in train_ids],float);ytr=y[train]
    Xte=np.asarray([r[0] for r in records if r[2] in TEST_IDS],float);yte=y[test]
    if not len(ytr) or not len(yte):raise RuntimeError("No labeled train or held-out samples")
    model=model_candidates()[selected];model.fit(Xtr,ytr);pred=model.predict(Xte)
    raw_proba=model.predict_proba(Xte);proba=np.zeros((len(Xte),len(CLASSES)))
    for j,label in enumerate(model.classes_):proba[:,CLASSES.index(label)]=raw_proba[:,j]
    report=classification_report(yte,pred,labels=CLASSES,output_dict=True,zero_division=0)
    cm=confusion_matrix(yte,pred,labels=CLASSES);cmn=cm/np.maximum(cm.sum(axis=1,keepdims=True),1)

    participant_summary=[]
    for pid in people:
        sub=[r for r in records if r[2]==pid]
        participant_summary.append({"participant_id":pid,"matched_1hz_frame_count":len(sub),
            "unique_posture_states":len({str(r[3]) for r in sub}),"class_counts":dict(Counter(r[1] for r in sub))})
    raw_labels=sorted(path.name for path in DATA.glob("Label*.csv"))
    matched_labels={name for item in details for name in item["label_files"]}
    summary={
      "dataset":{
        "citation":"Ong, L. & Wilhelm, E. (2025). Sitting Behaviors from Healthy Population Dataset: Raw data of sitting postures from pressure mats and bioradar. DataverseNL. https://doi.org/10.34894/ubdhlz",
        "pressure_files":details,"transferred_files":sorted(path.name for path in DATA.iterdir() if path.is_file()),
        "unpaired_label_files":sorted(set(raw_labels)-matched_labels),"matched_1hz_frames":len(records),
        "participant_summary":participant_summary},
      "split":{
        "train_participant_ids":train_ids,"test_participant_ids":TEST_IDS,"zero_subject_overlap":not bool(set(train_ids)&set(TEST_IDS)),
        "normalization_percentile":99,"train_only_global_ceiling_raw_units":ceiling,
        "normalization_fit":"all 1 Hz bins from training participants only; fold-local during GroupKFold",
        "pressure_rubric_thresholds_train_only":thresholds},
      "labeling":{
        "duration_cutoffs_seconds":{
          "LOW":"neutral; or both asymmetry and concentration below train medians; or non-neutral localized loading under 45 continuous seconds",
          "MEDIUM":"45-119 continuous seconds of non-neutral posture with localized pressure (asymmetry >= train median OR concentration >= train median)",
          "HIGH":"at least 120 continuous seconds of non-neutral posture with localized pressure, unless EMERGENCY criteria are met",
          "EMERGENCY":"at least 210 continuous seconds of non-neutral posture with BOTH asymmetry and concentration >= their train-only 75th percentiles"},
        "continuous_duration":"Consecutive 1 Hz seconds where the same non-neutral annotated posture and localized pressure condition co-occur; resets when either changes, annotation coverage is missing, or a time gap occurs",
        "pressure_asymmetry_formula":"(max(P1..P4)-min(P1..P4))/max(mean(P1..P4),1e-9)",
        "pressure_concentration_formula":"max(P1..P4)/max(sum(P1..P4),1e-9)","source_comments_used":False,"clinical_labels":False},
      "model":{
        "selected":selected,"selection":"highest mean GroupKFold macro-F1; mean accuracy breaks ties","cv":results,
        "test_accuracy":float(accuracy_score(yte,pred)),"macro_precision":report["macro avg"]["precision"],
        "macro_recall":report["macro avg"]["recall"],"macro_f1":report["macro avg"]["f1-score"],
        "weighted_precision":report["weighted avg"]["precision"],"weighted_recall":report["weighted avg"]["recall"],
        "weighted_f1":report["weighted avg"]["f1-score"],
        "per_class":{c:{k:report[c][k] for k in ("precision","recall","f1-score","support")} for c in CLASSES},
        "confusion_matrix":cm.tolist(),"confusion_matrix_labels":CLASSES,"test_frame_count":int(len(yte)),
        "class_counts":{"all":dict(Counter(y)),"test":dict(Counter(yte))}},
      "feature_schema":{
        "version":"features.v3.1.edge-immobility","window_seconds":300,"samples_per_second":1,
        "feature_names":FEATURES,"temperature_available":False,"humidity_available":False,
        "causal_features_computed_from":"direct P1..P4 quadrant readings only; no virtual grid dependency"}}

    (OUT/"metrics_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    fig,ax=plt.subplots(figsize=(9,8));im=ax.imshow(cmn,cmap="Blues",vmin=0,vmax=1)
    ax.set(xticks=range(4),yticks=range(4),xticklabels=CLASSES,yticklabels=CLASSES,
        xlabel="Predicted",ylabel="Posture-load proxy",title="Participant-held-out normalized confusion matrix")
    for i in range(4):
        for j in range(4):ax.text(j,i,f"{cmn[i,j]:.2f}\\n(n={cm[i,j]})",ha="center",va="center",fontsize=13,color="white" if cmn[i,j]>.55 else "black")
    fig.colorbar(im,ax=ax,fraction=.046);fig.tight_layout();fig.savefig(OUT/"fig_confusion_matrix.png",dpi=300);plt.close(fig)
    fig,ax=plt.subplots(figsize=(10,6));x=np.arange(4);w=.25
    for j,key in enumerate(("precision","recall","f1-score")):
        ax.bar(x+(j-1)*w,[report[c][key] for c in CLASSES],w,label=key.title())
    ax.set(xticks=x,xticklabels=CLASSES,ylim=(0,1.05),ylabel="Score",title="Per-class held-out metrics")
    ax.legend();fig.tight_layout();fig.savefig(OUT/"fig_class_metrics.png",dpi=300);plt.close(fig)
    fig,ax=plt.subplots(figsize=(9,7));yb=label_binarize(yte,classes=CLASSES)
    for i,c in enumerate(CLASSES):
        if len(np.unique(yb[:,i]))<2:continue
        precision,recall,_=precision_recall_curve(yb[:,i],proba[:,i])
        ap=average_precision_score(yb[:,i],proba[:,i]);ax.plot(recall,precision,lw=2,label=f"{c} (AP={ap:.2f})")
    ax.set(xlim=(0,1),ylim=(0,1.05),xlabel="Recall",ylabel="Precision",title="One-vs-rest precision-recall (unseen participants)")
    ax.legend();fig.tight_layout();fig.savefig(OUT/"fig_pr_curves.png",dpi=300);plt.close(fig)

    rubric="""# Groningen external dataset and labeling rubric

## Source and limits

Ong, L. & Wilhelm, E. (2025), *Sitting Behaviors from Healthy Population Dataset: Raw data of sitting postures from pressure mats and bioradar*, DataverseNL, [DOI 10.34894/ubdhlz](https://doi.org/10.34894/ubdhlz). The source has 16?16 pressure mats and video-coded posture annotations. It contains no pressure-injury or clinical-emergency labels. These four classes are posture/load proxy labels, not clinical risk.

## Resampling and causal features

Every recording is resampled before hold durations and features are computed. Frames are placed into exact integer-second bins; each bin's 16?16 pressure matrix is the cell-wise mean of its raw frames, and its posture label is the modal carried-forward annotation state for that second. Bins without annotation coverage are excluded. This produces a 1 Hz series, so a 300-sample causal window represents 300 seconds. Free-text comments are excluded.

P1?P4 are the 90th-percentile pressure values in the four 8?8 mat quadrants: P1 rows 0:8/cols 0:8, P2 rows 0:8/cols 8:16, P3 rows 8:16/cols 0:8, P4 rows 8:16/cols 8:16. Pressure asymmetry is `(max(P1..P4)-min(P1..P4))/max(mean(P1..P4), 1e-9)`; concentration is `max(P1..P4)/max(sum(P1..P4), 1e-9)`. The global 99th-percentile normalization ceiling and median/75th-percentile pressure thresholds are fit only on training participants, and are refit inside each CV fold using that fold's training subjects.

The feature schema is `features.v3.1.edge-immobility`: all 30 `features.v3.causal-session-time` features plus quadrant shares, instantaneous asymmetry/concentration, rolling means and standard deviations of asymmetry, concentration, and center-of-pressure x/y over 30, 60, 120, and 300 seconds, and pressure-only immobility features. `stillness_duration_seconds` counts consecutive seconds where the maximum absolute change in quadrant share is under 0.03 and center-of-pressure movement is under 0.05, capped at 300. `rolling_motion_30s`, `rolling_motion_120s`, and `rolling_motion_300s` are rolling mean L1 share changes. `sustained_localized_load_seconds` counts consecutive seconds meeting the train-median asymmetry OR concentration criterion, capped at 300. These causal features use only P1?P4 and never posture labels. Temperature and humidity are unavailable.

## Biomechanical posture/load rubric

Neutral means sagittal `s` (straight), frontal `c` (centered), transverse `s` (straight), leg-cross `n` (no crossing), leg `s`, and left leg blank or `s`. A continuous non-neutral localized hold requires the same annotated non-neutral posture and localized pressure in consecutive 1 Hz seconds. Duration resets when posture changes, localized pressure stops, annotation coverage is missing, or a time gap occurs. Localized pressure means asymmetry at or above the training median OR concentration at or above the training median. Balanced pressure means both metrics are below their training medians.

- **LOW:** neutral posture; or balanced pressure; or a non-neutral posture with localized loading for less than 45 continuous seconds.
- **MEDIUM:** non-neutral posture with localized loading for 45?119 continuous seconds.
- **HIGH:** non-neutral posture with localized loading for at least 120 continuous seconds, unless EMERGENCY criteria are met.
- **EMERGENCY:** non-neutral posture with localized loading for at least 210 continuous seconds and BOTH asymmetry and concentration at or above their training-only 75th percentiles.

All duration thresholds are observable within the trailing 300-second causal window. Pressure comparisons use relative training distributions, not RiskEngine thresholds. These rules create proxy targets and do not establish clinical risk.

## Evaluation

The untouched test participants are SB_C175D80 and SB_C477R62. The other five participants are used for five-fold GroupKFold, with fold-local normalization and pressure thresholds. Class-balanced Random Forest, Extra Trees, HistGradientBoosting, and Logistic Regression candidates are ranked by mean grouped macro-F1, with mean accuracy breaking ties. The selected model is evaluated once on the two fixed test participants.
"""
    (OUT/"rubric.md").write_text(rubric,encoding="utf-8")
    print(json.dumps(summary,indent=2),flush=True)

if __name__=="__main__":main()
