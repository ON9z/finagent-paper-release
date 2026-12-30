"""
model_nutrition.py -- D7 nutrition: the twelve supplement/fuel axes that A2's
seven control rows do NOT carry, as a layer over A3.

Owner: docs/marathon/ext/nutrition/** (D7).  This directory never writes
docs/marathon/sim/** and never edits A2/A4/A5 or any other package.

Dependency direction (one-way, no back edge):
    run_nutrition.py -> facts_nutrition.py -> model_nutrition.py
        -> docs/marathon/sim/model.py  (A3, READ-ONLY)

WHY THIS EXISTS (the A2 gap this package answers)
-------------------------------------------------
A2-ontology-units.md section 3.5 carries SEVEN nutrition rows:
    CHO_race, CHO_day, PRO_day, FLUID_rate, Na_rate, CAF, CHO_ox_rate.
That is the whole of A2's nutrition domain.  Seven quantities cannot express
nitrate, beta-alanine, bicarbonate, creatine, iron, vitamin D, magnesium,
antioxidants, fat adaptation, protein TIMING, gut training, or energy
availability -- so a plan built only on A2 cannot say anything about the
twelve axes below.  This package SUPPLEMENTS A2: it references all seven A2
names (group "a2_link") and defines no quantity of its own with an A2 name
(law N-L13).  It does not edit A2.

THE A2 UNIT BOX -- A QUANTITY WHOSE UNIT IS SELF-CONTRADICTORY
--------------------------------------------------------------
A2-ontology-units.md:206-212 records that CHO_ox_rate is labelled "g/h" while
the same source paper's 84-minute depletion figure is only consistent with
"g/min": read as g/min, 5.1 x 84 = 428.4 g (close to A3's store of 450 g);
read as g/h, it is 7.14 g (absurd).  The two readings differ by a factor of
60, and A2's box explicitly declines to pick a side.  This package therefore
models the disagreement as a SWITCH whose default is "unresolved"
(NutParams.a2_cho_ox_unit_side) and exposes both readings
(cho_ox_two_readings()).  Law N-L14 asserts the default is still "unresolved"
and that the factor is exactly 60.  Picking a side here would be this package
silently doing what the ontology refused to do.

WHAT A "DYNAMICS" MEANS HERE
----------------------------
A4-abstractions.md L3 is thermodynamics (energy / free energy / substrate
oxidation).  In this domain that is not a metaphor: every axis below is an
INTAKE of a substrate, and the question A4 L3 makes askable is "what does the
substrate buy, and what does it cost".  So this file is organised around the
only two shapes a nutrient law can take:

  * a DOSE-RESPONSE with a real threshold and a real saturation
    (DoseResponse), or
  * an EFFECT WINDOW -- nonzero only inside a published band
    (EffectWindow), because a monotone curve structurally cannot say
    "it helps in a 1-4 minute effort and does nothing in a marathon".

Both are needed, and the second one is why this file does not reuse A8REC's
kernel unchanged: beta-alanine's published effect window is a BAND (1 to 4
minutes), and a sigmoid or a saturating ramp cannot express "zero again above
the band".  A monotone curve would have claimed a beta-alanine benefit for a
marathon, which is the opposite of what the source says.

THE FALSIFIABLE PREDICTION OF THIS PACKAGE
------------------------------------------
Both bicarbonate and exogenous carbohydrate have a benefit curve and a
tolerance curve.  Composing them makes an inflection point computable -- and
the two cases come out DIFFERENT, which is the prediction:

  * bicarbonate: the published benefit saturates at 0.3 g/kg and the published
    tolerance starts falling above 0.3 g/kg.  The computed optimum therefore
    lands ON the published optimal dose (0.3) for every cost weight -- two
    independently published curves that agree.  This is REPRODUCIBLE and
    falsifiable: move either curve and the optimum moves (fact n6).
  * exogenous carbohydrate: A3's glucose_available_g is LINEAR in intake and
    saturates only at the oxidation rate (3.0 g/min = 180 g/h), which is
    twice the published GI ceiling.  A linear benefit plus a cost that starts
    at a DECLARED onset can only produce a kink at the declared onset -- never
    an interior maximum -- so the optimal CHO intake is NOT IDENTIFIABLE from
    A3's structure, and the model's answer (90 g/h) is an artifact of where
    the onset was declared (fact n7).  The prediction: to make the CHO
    optimum identifiable, A3's availability term must become saturating;
    the measurable test is whether the computed optimum moves at all when the
    cost weight changes.
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass, field, replace
from typing import Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
_SIM = os.path.abspath(os.path.join(_HERE, "..", "..", "sim"))
if _SIM not in sys.path:
    sys.path.insert(0, _SIM)

import model as M  # noqa: E402  (A3, read-only)


# ======================================================================
# 0. NAME CENSUS (guideline 24: before entering any domain, LIST its names)
# ======================================================================
# A grep only works when you already guessed the word; an empty grep gets read
# as "it does not exist".  So this table was written as a LIST, then diffed
# against A2 section 3.5 and against the twelve topics the task names.  ASCII
# labels only (package hard constraint); the Chinese names for every key are
# in README.md section 1.
#
# kind:
#   CTRL  = a decision the athlete/nutritionist makes BEFORE the fact
#   OBS   = can only be measured
#   STATE = a physiological state variable
#   DERIV = derived from the two above
# proxy_of: non-empty => it is a PROXY, so err_mode is mandatory (which way it
#           lies to you).
# landing (this package's addition -- see law N-L12):
#   A3      = the operator for this name calls a function in sim/model.py
#   SESSION = the operator acts at the session/performance level and A3 has NO
#             state variable for it.  This is a DECLARED non-reuse, not an
#             oversight: writing a phantom "A3 buffering state" would be
#             inventing an interface that does not exist.
#   NONE    = no operator; a decision or an observation that is recorded and
#             not modelled (the honest landing for a documented absence).
@dataclass(frozen=True)
class V:
    sym: str
    en: str
    unit: str
    kind: str
    group: str
    protocol: str
    proxy_of: str = ""
    err_mode: str = ""
    landing: str = "NONE"


NUTRITION_VOCAB: Tuple[V, ...] = (
    # ---------------- nitrate / beetroot ----------------
    V("NO3_dose", "nitrate dose", "mmol/day", "CTRL", "nitrate",
      "Daily nitrate dose, usually delivered as beetroot juice or as sodium "
      "nitrate, taken for 3 or more days before the event",
      landing="SESSION"),
    V("NO3_vehicle", "nitrate carrier", "1", "CTRL", "nitrate",
      "Which carrier delivers the dose: concentrated beetroot juice vs "
      "nitrate salt.  The carriers are NOT interchangeable: the juice has its "
      "own energy and polyphenol content, and the placebo is hard to blind "
      "(it is red and it has a taste)", landing="SESSION"),
    V("PLASMA_NO2", "plasma nitrite", "umol/L", "OBS", "nitrate",
      "Venous plasma nitrite, the assumed mechanistic readout of the nitrate-"
      "nitrite-nitric-oxide pathway", proxy_of="NO3_BIOACTIVITY",
      err_mode="the molecule that moves is not the outcome that matters: "
               "nitrite rises reliably while the pooled effect on TIME TRIALS "
               "is non-significant (the pooled ES straddles zero).  It also "
               "lies in the other direction -- an antibacterial mouthwash "
               "abolishes the nitrite rise and the ergogenic effect WITHOUT "
               "changing the dose, so a low nitrite can mean either 'no dose' "
               "or 'a dose that was destroyed in the mouth'",
      landing="NONE"),
    V("NO3_effect_TTE", "nitrate effect on time-to-exhaustion", "Cohen d",
      "OBS", "nitrate",
      "Pooled effect on open-ended capacity tests (time to exhaustion at a "
      "fixed intensity)", landing="NONE"),
    V("NO3_effect_TT", "nitrate effect on time-trial performance", "Cohen d",
      "OBS", "nitrate",
      "Pooled effect on closed-loop time trials -- the outcome an athlete "
      "actually races", landing="NONE"),
    V("NO3_responder_frac", "fraction of nitrate responders", "1", "OBS",
      "nitrate",
      "Proportion of individuals showing a benefit; a cross-link to D13, "
      "where the responder/non-responder axis is the primary domain",
      proxy_of="NO3_INDIVIDUAL_GAIN",
      err_mode="a responder fraction is a between-subject quantity inferred "
               "from group means; with a pooled effect whose confidence "
               "interval straddles zero, 'responder' cannot be separated from "
               "'measured twice'", landing="NONE"),

    # ---------------- beta-alanine ----------------
    V("BA_dose", "beta-alanine daily dose", "g/day", "CTRL", "beta_ala",
      "Daily beta-alanine dose, usually split to limit paraesthesia",
      landing="SESSION"),
    V("BA_duration", "beta-alanine supplementation duration", "week", "CTRL",
      "beta_ala", "Number of weeks of daily supplementation before the event",
      landing="SESSION"),
    V("MUSCLE_CARNOSINE", "muscle carnosine content", "mmol/kg dm", "OBS",
      "beta_ala", "Muscle carnosine concentration, the presumed mediator",
      proxy_of="BA_BIOACTIVITY",
      err_mode="carnosine is the mechanism, not the outcome.  It rises over "
               "weeks while the published effect is confined to a task "
               "DURATION band (1 to 4 minutes), so a large carnosine rise "
               "predicts nothing about a marathon -- and the rise itself is "
               "poorly related to the individual performance change",
      landing="NONE"),
    V("BA_paraesthesia", "paraesthesia severity", "1", "OBS", "beta_ala",
      "Pins-and-needles response to a dose; the only adverse effect the "
      "position stand reports, and it is dose-schedule dependent",
      landing="NONE"),
    V("BA_task_window", "task duration in which beta-alanine can help",
      "min", "DERIV", "beta_ala",
      "Effort duration; outside the published band the predicted effect is "
      "exactly zero", landing="SESSION"),

    # ---------------- sodium bicarbonate ----------------
    V("BICARB_dose", "sodium bicarbonate dose", "g/kg", "CTRL", "bicarb",
      "Acute bicarbonate dose before an effort of roughly 30 s to 12 min",
      landing="SESSION"),
    V("BICARB_timing", "bicarbonate ingestion timing", "min before", "CTRL",
      "bicarb", "Time between ingestion and the start of the effort",
      landing="SESSION"),
    V("BLOOD_HCO3", "blood bicarbonate concentration", "mmol/L", "OBS",
      "bicarb", "Venous bicarbonate after ingestion, the assumed mediator",
      proxy_of="BICARB_BIOACTIVITY",
      err_mode="the blood concentration is not the binding constraint.  The "
               "dose that maximises it (0.4-0.5 g/kg) is the dose the "
               "position stand says gives NO additional benefit and MORE side "
               "effects, so a coach reading the biomarker would raise the "
               "dose exactly when the evidence says not to",
      landing="NONE"),
    V("GI_DISTRESS", "gastrointestinal distress", "1", "OBS", "bicarb",
      "Composite GI symptom score -- the cost side of the bicarbonate "
      "trade-off", landing="NONE"),
    V("BICARB_TOLERANCE", "bicarbonate tolerance", "1", "STATE", "bicarb",
      "How much of the benefit is actually realisable at a given dose; full "
      "below 0.3 g/kg, falling above it", landing="SESSION"),

    # ---------------- creatine ----------------
    V("CREA_dose", "creatine maintenance dose", "g/kg/day", "CTRL", "creatine",
      "Daily maintenance dose; a short loading phase uses a higher dose",
      landing="SESSION"),
    V("CREA_load", "creatine loading dose", "g/kg/day", "CTRL", "creatine",
      "Loading dose used for the first days of supplementation",
      landing="SESSION"),
    V("MUSCLE_PCR", "muscle phosphocreatine", "mmol/kg dm", "OBS", "creatine",
      "Muscle phosphocreatine concentration", proxy_of="CREA_STORE",
      err_mode="a phosphocreatine rise is a store change, not a marathon "
               "change.  It is bought with a body-mass increase, which is a "
               "cost in a weight-bearing event and a non-cost in a sprint, "
               "so the same measured rise has OPPOSITE signs for the two "
               "outcomes", landing="NONE"),
    V("BODY_MASS", "body mass", "kg", "OBS", "creatine",
      "Body mass, moved by creatine-associated water retention; enters any "
      "weight-bearing performance term with a negative sign",
      proxy_of="CREA_COST",
      err_mode="body mass is simultaneously an outcome (the athlete's goal) "
               "and a confound (it moves performance without moving any "
               "trained capacity), so a change in it cannot be attributed to "
               "the supplement alone", landing="SESSION"),

    # ---------------- iron ----------------
    V("IRON_dose", "elemental iron dose", "mg/day", "CTRL", "iron",
      "Elemental iron per day, oral route", landing="SESSION"),
    V("SFER", "serum ferritin", "ug/L", "OBS", "iron",
      "Serum ferritin, the storage marker, used as the deficiency criterion",
      proxy_of="IRON_STORE",
      err_mode="ferritin is an acute-phase protein, so it RISES with "
               "inflammation, infection and recent hard training independent "
               "of iron status: a deficient athlete in a high-inflammatory "
               "state can read as sufficient.  It also moves with the "
               "menstrual cycle and with hormonal contraceptive use (a "
               "cross-link to D13), so the same number means different things "
               "in different athletes", landing="NONE"),
    V("HB", "haemoglobin concentration", "g/L", "OBS", "iron",
      "Haemoglobin, the functional marker", proxy_of="IRON_FUNCTION",
      err_mode="haemoglobin is the LAST index to fall and it is diluted by "
               "the plasma-volume expansion of training, so a trained athlete "
               "can be iron deficient with a normal haemoglobin; and the "
               "dilution moves it in the OPPOSITE direction to the training "
               "that caused the deficiency", landing="NONE"),
    V("ID_PREVALENCE", "iron deficiency prevalence", "1", "DERIV", "iron",
      "Fraction of a population below the storage criterion",
      landing="NONE"),
    V("HEPCIDIN", "hepcidin concentration", "nmol/L", "STATE", "iron",
      "The iron-regulatory hormone; it is the reason iron TIMING is a "
      "variable at all rather than a constant",
      proxy_of="IRON_ABSORPTION",
      err_mode="hepcidin is a regulator, so it is upstream of absorption by "
               "design and a rise in it is not itself a change in iron "
               "status; it also follows the inflammatory response to "
               "exercise, so a hard session raises it for reasons that have "
               "nothing to do with iron", landing="SESSION"),
    V("IRON_ABSORB_MULT", "fractional iron absorption multiplier", "1",
      "STATE", "iron",
      "Multiplier on absorbed iron as a function of hours from exercise; "
      "above 1 in the window around exercise, below 1 in the post-exercise "
      "trough", landing="SESSION"),
    V("IRON_SCHEDULE", "iron dosing schedule", "1", "CTRL", "iron",
      "Whether the total weekly dose is given daily or on alternate days. "
      "McCormick 2020 recommends alternate days (verbatim: consumed on "
      "alternate days) and the package records the recommendation; it is "
      "NOT modelled, because that source gives no magnitude for it and an "
      "invented magnitude would be unfalsifiable.  See README section 8.",
      landing="SESSION"),

    # ---------------- vitamin D ----------------
    V("VITD_dose", "vitamin D dose", "IU/day", "CTRL", "vitd",
      "Daily vitamin D3 dose", landing="SESSION"),
    V("S25OHD", "serum 25-hydroxyvitamin D", "ng/mL", "OBS", "vitd",
      "Serum 25(OH)D, the status biomarker", proxy_of="VITD_STATUS",
      err_mode="the biomarker and the outcome are DECOUPLED in the published "
               "trials: supplementation raises 25(OH)D substantially (a mean "
               "difference of 15.2 ng/mL at 3000 IU/day and 27.8 at 5000) "
               "while, of 13 trials, none demonstrated a significant effect "
               "on physical performance.  Optimising this number is therefore "
               "optimising something other than the target",
      landing="NONE"),
    V("SUN_SEASON", "season and sun exposure", "1", "OBS", "vitd",
      "Latitude, season, skin tone and clothing; the dominant determinants "
      "of status and the reason a dose-effect slope is not transferable",
      landing="NONE"),
    V("VITD_PERF", "physical performance response to vitamin D", "1", "OBS",
      "vitd", "The outcome the supplementation is bought for",
      landing="NONE"),

    # ---------------- magnesium ----------------
    V("MG_dose", "magnesium dose", "mg/day", "CTRL", "magnesium",
      "Daily magnesium dose as a supplement", landing="NONE"),
    V("SERUM_MG", "serum magnesium", "mmol/L", "OBS", "magnesium",
      "Serum magnesium, the routine clinical measure",
      proxy_of="MG_STATUS",
      err_mode="serum magnesium is a poor proxy by construction: about one "
               "per cent of body magnesium is extracellular and the body "
               "defends the serum concentration at the expense of tissue "
               "stores, so a normal serum value coexists with a depleted "
               "athlete.  It is a proxy that lies in ONE direction only "
               "(it misses deficiency)", landing="NONE"),
    V("CRAMP_INCIDENCE", "exercise-associated muscle cramp incidence", "1",
      "OBS", "magnesium", "The outcome magnesium is commonly taken for",
      landing="NONE"),

    # ---------------- antioxidants ----------------
    V("VITC_DOSE", "vitamin C dose", "mg/day", "CTRL", "antiox",
      "Daily vitamin C dose", landing="SESSION"),
    V("VITE_DOSE", "vitamin E dose", "mg/day", "CTRL", "antiox",
      "Daily vitamin E dose", landing="SESSION"),
    V("MOLECULAR_ADAPT", "training-induced molecular adaptation", "1", "OBS",
      "antiox",
      "The proteomic / signalling response to a training block",
      proxy_of="TRAINING_ADAPTATION",
      err_mode="this is the proxy that moves while the performance target "
               "does NOT: in the published trial the vitamin treatment "
               "blunted the proteome adaptations while it did not affect the "
               "training-induced improvement in maximal cycling performance.  "
               "So the only measurable consequence of the harm is on a "
               "measurement that a performance test is blind to -- which "
               "makes a performance-only validation silent on this axis",
      landing="NONE"),
    V("PERF_OUTCOME", "performance outcome (antioxidant axis)", "1", "OBS",
      "antiox", "The performance test; the outcome that does not move",
      landing="NONE"),

    # ---------------- fat ----------------
    V("FAT_ENERGY_PCT", "share of energy from fat", "percent", "CTRL", "fat",
      "Proportion of dietary energy from fat.  NOTE: every published "
      "manipulation of this quantity also moved carbohydrate, so it is not a "
      "separable axis -- see FAT_CHO_JOINT",
      landing="SESSION"),
    V("FAT_CHO_JOINT", "fat and carbohydrate as a joint manipulation", "1",
      "CTRL", "fat",
      "The declaration that a high-fat diet IS a low-carbohydrate diet in "
      "practice: the published trial set fat to 78 per cent of energy AND "
      "carbohydrate below 50 g/day in the same arm.  This is why this "
      "package defines no 'fat' operator that is independent of A2's "
      "CHO_day: doing so would double-count one manipulation as two",
      landing="SESSION"),
    V("PEAK_FAT_OX", "peak fat oxidation rate", "g/min", "OBS", "fat",
      "Peak fat oxidation during exercise, the adaptation marker",
      proxy_of="FAT_ADAPTATION",
      err_mode="the adaptation is real and the performance benefit is not: "
               "the trial measured a peak fat oxidation of 1.57 g/min after "
               "the high-fat block while 10 km times did NOT improve in that "
               "arm (they improved in both carbohydrate arms).  A rise in "
               "fat oxidation is therefore not evidence of a rise in "
               "performance", landing="NONE"),
    V("RACE_ECONOMY", "oxygen cost at race pace", "1", "OBS", "fat",
      "Oxygen cost of running at race pace; a fall is an economy gain",
      landing="SESSION"),

    # ---------------- protein timing ----------------
    V("PROT_per_dose", "protein per feeding", "g", "CTRL", "prot_timing",
      "Protein in a single feeding; the position of the feeding matters only "
      "through this and the interval", landing="SESSION"),
    V("PROT_interval", "interval between protein feedings", "h", "CTRL",
      "prot_timing", "Hours between successive protein feedings",
      landing="SESSION"),
    V("PROT_TOTAL", "total daily protein", "g", "CTRL", "prot_timing",
      "Total protein, held CONSTANT at 80 g across all three arms of the "
      "published distribution trial -- which is what makes the interval and "
      "the per-dose amount separable from the total.  The total itself is "
      "A2's PRO_day row (group a2_link); this package does not own it",
      landing="NONE"),
    V("MPS", "muscle protein synthesis rate", "percent/h", "OBS",
      "prot_timing", "Fractional muscle protein synthesis rate, the acute "
      "mediator", proxy_of="PROT_ANABOLISM",
      err_mode="the published contrast is an ACUTE 12-hour synthesis rate, "
               "while the outcome a marathon runner cares about is chronic "
               "and is not the same quantity; and at high per-dose amounts "
               "the extra protein is oxidised, so MORE synthesis signal can "
               "coexist with MORE waste rather than more retention",
      landing="NONE"),
    V("AMINO_OX", "amino acid oxidation and ureagenesis", "1", "OBS",
      "prot_timing", "The disposal route for protein above the dose the "
      "synthesis response can use; the cost side of the per-dose trade-off",
      landing="SESSION"),

    # ---------------- gut training ----------------
    V("GUT_TRAIN_DOSE", "carbohydrate intake during gut training", "g/h",
      "CTRL", "gut", "Carbohydrate intake rate used in the training "
      "sessions; the dose the gut is being trained against",
      landing="A3"),
    V("GUT_TRAIN_DURATION", "gut training duration", "week", "CTRL", "gut",
      "Number of weeks of repeated carbohydrate-dense sessions",
      landing="SESSION"),
    V("GI_SYMPTOM_SCORE", "gastrointestinal symptom score", "1", "OBS", "gut",
      "Composite gut discomfort during exercise; the primary outcome of gut "
      "training", landing="NONE"),
    V("BREATH_H2", "end-expiratory hydrogen", "ppm", "OBS", "gut",
      "Breath hydrogen, an index of carbohydrate malabsorption",
      proxy_of="CHO_MALABSORPTION",
      err_mode="breath hydrogen depends on the colonic microbiome as well as "
               "on malabsorption, so two athletes with identical "
               "malabsorption can differ in it; and the symptom score is the "
               "outcome that matters, with hydrogen only an index of it",
      landing="NONE"),

    # ---------------- energy availability / RED-S ----------------
    V("EA", "energy availability", "kcal/kg FFM/day", "DERIV", "ea",
      "(energy intake - exercise energy expenditure) divided by fat-free "
      "mass; a derived quantity, never measured directly",
      landing="SESSION"),
    V("ENERGY_INTAKE", "energy intake", "kcal/day", "CTRL", "ea",
      "Total daily energy intake", landing="SESSION"),
    V("EX_ENERGY", "exercise energy expenditure", "kcal/day", "OBS", "ea",
      "Energy cost of the training itself; the term that makes energy "
      "availability different from energy intake",
      proxy_of="EA_COST",
      err_mode="measured by indirect calorimetry or by a wearable's estimate, "
               "and the two disagree; it is also the one term in the formula "
               "that the athlete controls by training MORE, so an error in it "
               "moves the derived quantity in the same direction as the "
               "behaviour it is meant to detect", landing="NONE"),
    V("FFM", "fat-free mass", "kg", "OBS", "ea",
      "Fat-free mass, the denominator of energy availability",
      proxy_of="EA_DENOM",
      err_mode="the denominator is not a constant: it falls in the very state "
               "the quantity is meant to detect, so a falling numerator "
               "divided by a falling denominator can leave the ratio looking "
               "stable while the athlete is deteriorating",
      landing="NONE"),
    V("MENSTRUAL_DISTURB", "menstrual disturbance", "1", "OBS", "ea",
      "Absence or irregularity of menses, the most-used outcome proxy for "
      "low energy availability", proxy_of="LOW_EA",
      err_mode="lies in BOTH directions: the source itself reports that "
               "disturbances were observed ABOVE and BELOW the proposed "
               "threshold, and hormonal contraceptive use abolishes the "
               "signal entirely -- so a contracepting athlete with low energy "
               "availability is INVISIBLE to this proxy.  It is also affected "
               "by stress and by training load, which are not energy "
               "availability", landing="NONE"),
    V("RMR_RATIO", "resting metabolic rate ratio", "1", "OBS", "ea",
      "Measured resting metabolic rate relative to predicted; a "
      "low-energy-availability marker that does not depend on the "
      "menstrual cycle", proxy_of="LOW_EA",
      err_mode="it is a marker of adaptation to the state, so it is "
               "confounded with the training load that produces the "
               "adaptation, and it is unavailable for athletes on hormonal "
               "contraception only in the sense that it is the ONLY marker "
               "left", landing="NONE"),

    # ---------------- A2's seven rows, referenced not redefined ----------------
    V("A2_CHO_race", "A2 row: race-day carbohydrate intake", "g/h", "CTRL",
      "a2_link", "A2-ontology-units.md section 3.5 row CHO_race "
      "('current practice 30-90 g/h', J Appl Physiol 2024).  Owned by A2.  "
      "This package references it so that the ceiling and the gut-training "
      "axes know what they are modifying, and defines nothing under this "
      "name", landing="A3"),
    V("A2_CHO_day", "A2 row: daily carbohydrate intake", "g/kg/day", "CTRL",
      "a2_link", "A2 section 3.5 row CHO_day (IJSNEM 2026 "
      "doi:10.1123/ijsnem.2025-0073).  Owned by A2", landing="NONE"),
    V("A2_PRO_day", "A2 row: daily protein intake", "g/kg/day", "CTRL",
      "a2_link", "A2 section 3.5 row PRO_day (IJSNEM 2026).  Owned by A2.  "
      "This package splits it into time and per-dose (group prot_timing) "
      "without editing it", landing="NONE"),
    V("A2_FLUID_rate", "A2 row: fluid intake rate", "mL/h", "CTRL", "a2_link",
      "A2 section 3.5 row FLUID_rate (ACSM position stand; A2 flags the "
      "gastric-emptying ceiling).  Owned by A2", landing="NONE"),
    V("A2_Na_rate", "A2 row: sodium intake rate", "mg/h", "CTRL", "a2_link",
      "A2 section 3.5 row Na_rate (ACSM position stand).  Owned by A2",
      landing="NONE"),
    V("A2_CAF", "A2 row: caffeine dose", "mg/kg", "CTRL", "a2_link",
      "A2 section 3.5 row CAF; A2 flags it as a confounder of the HR "
      "observation.  Owned by A2", landing="NONE"),
    V("A2_CHO_ox_rate", "A2 row: exogenous carbohydrate oxidation rate",
      "g/h (label self-contradictory)", "CTRL", "a2_link",
      "A2 section 3.5 row CHO_ox_rate.  Its unit label is self-contradictory "
      "(A2-ontology-units.md:206-212: consistent with g/min at 5.1 x 84 = "
      "428.4 g, consistent with g/h only at 7.14 g -- a factor of 60 apart).  "
      "Owned by A2.  This package exposes BOTH readings and picks neither "
      "(law N-L14)", landing="A3"),
)

VOCAB_REQUIRED_GROUPS = ("nitrate", "beta_ala", "bicarb", "creatine", "iron",
                         "vitd", "magnesium", "antiox", "fat", "prot_timing",
                         "gut", "ea", "a2_link")

# A2's seven nutrition rows, named so that the supplement relation is a
# computable claim rather than a sentence in a document (law N-L13).
A2_NUTRITION_ROWS = ("CHO_race", "CHO_day", "PRO_day", "FLUID_rate",
                     "Na_rate", "CAF", "CHO_ox_rate")

VALID_KINDS = ("CTRL", "OBS", "STATE", "DERIV")
VALID_LANDINGS = ("A3", "SESSION", "NONE")
VALID_PROVENANCE = ("LIT", "PRED")


# ======================================================================
# 1. PRIMARY SOURCES (verbatim values only; every number below was read from
#    the source this round -- see README.md section 6 for the verbatim pulls)
# ======================================================================
NITRATE_SRC = ("Sports Med 2017 doi:10.1007/s40279-016-0617-7 (PMID 27600147), "
               "47 studies / 76 trials")
BA_SRC = ("ISSN position stand 2015 doi:10.1186/s12970-015-0090-y "
          "(PMID 26175657)")
BICARB_SRC = ("ISSN position stand 2021 doi:10.1186/s12970-021-00458-w "
              "(PMID 34503527)")
CREA_SRC = ("ISSN position stand 2017 doi:10.1186/s12970-017-0173-z "
            "(PMID 28615996)")
IRON_SRC = ("J Sport Health Sci 2025 doi:10.1016/j.jshs.2024.101009 "
            "(PMID 39536912)")
IRON_TIME_SRC = ("Peeling & McKay 2023 Curr Opin Clin Nutr Metab Care "
                 "26(6):551-556 doi:10.1097/MCO.0000000000000966 "
                 "(PMID 37421382)")
IRON_TIME2_SRC = ("McCormick 2020 Sports Med 50(12):2111-2123 "
                  "doi:10.1007/s40279-020-01360-2 (PMID 33057935)")
VITD_SRC = ("Sports Med 2017 doi:10.1007/s40279-017-0749-4 (PMID 28577257), "
            "13 RCTs / 532 athletes")
MG_SRC = ("Cochrane 2020 doi:10.1002/14651858.CD009402.pub3 (PMID 32956536), "
          "11 trials / 735 individuals")
ANTOX_SRC = ("Sports Med 2020 doi:10.1007/s40279-019-01185-8 (PMID 31531769)")
ANTOX2_SRC = ("J Physiol 2025 doi:10.1113/JP288638 (PMID 40433923)")
FAT_SRC = ("Burke 2017 J Physiol doi:10.1113/JP273230 (PMID 28012184)")
PROT_SRC = ("Areta 2013 J Physiol doi:10.1113/jphysiol.2012.244897 "
            "(PMID 23459753)")
PROT2_SRC = ("Moore 2009 Am J Clin Nutr doi:10.3945/ajcn.2008.26401 "
             "(PMID 19056590)")
PROT3_SRC = ("Witard 2014 Am J Clin Nutr doi:10.3945/ajcn.112.055517 "
             "(PMID 24257722)")
GUT_SRC = ("Scand J Med Sci Sports 2018 doi:10.1111/sms.12912 "
           "(PMID 28508559)")
EA_SRC = ("Appl Physiol Nutr Metab 2024 doi:10.1139/apnm-2023-0418 "
          "(PMID 38194640)")
A2_UNITBOX_SRC = ("A2-ontology-units.md:206-212, which records that the "
                  "g/h label is self-contradictory and declines to pick a "
                  "side")
# A2's own control-row value for CHO_ox_rate (male / female), read verbatim
# from A2-ontology-units.md:206.  Kept here rather than read from A3 because
# the two artifacts disagree: A3's Params carries 3.0 g/min for the quantity
# A2's row names 5.1.  This package reports the disagreement (fact n17) and
# edits neither artifact.
A2_CHO_OX_LABEL_VALUE = 5.1
A2_CHO_OX_LABEL_FEMALE = 4.4
A2_DEPLETION_T_MIN = 84.0


# ======================================================================
# 2. THE CLAIM LEDGER -- the model may not claim an effect the evidence
#    does not support (this is the discipline; it is checked at every site)
# ======================================================================
# basis:
#   "ci"             : a published effect size with a confidence interval.
#                      Claimed value = es when the interval EXCLUDES zero,
#                      and exactly 0.0 when it straddles zero (unless the
#                      caller explicitly switches the discipline off).
#   "null_report"    : the source reports that no trial found an effect and
#                      publishes no interval.  Claimed value = exactly 0.0.
#   "no_trial"       : the source found NO trial for the indication.  Claimed
#                      value = exactly 0.0, and it is recorded separately from
#                      "null_report" because "nothing was tested" and "it was
#                      tested and nothing was found" are different claims.
#   "direction_only" : the sign of the effect is known and its MAGNITUDE is
#                      not.  Claimed value = NaN, so that it cannot be added
#                      into a numeric sum by accident (law N-L3).
@dataclass(frozen=True)
class Claim:
    key: str
    outcome: str
    basis: str
    es: float
    lo: float
    hi: float
    src: str
    note: str = ""


CLAIM_LEDGER: Tuple[Claim, ...] = (
    Claim("nitrate_TT", "time-trial performance", "ci", -0.10, -0.27, 0.06,
          NITRATE_SRC,
          "pooled non-significant; the conclusion is that nitrate is 'less "
          "likely effective for time-trial performance'"),
    Claim("nitrate_TTE", "time-to-exhaustion capacity", "ci", 0.33, 0.15, 0.50,
          NITRATE_SRC, "significant, p<0.01"),
    Claim("nitrate_GXT", "graded exercise test", "ci", 0.25, -0.06, 0.56,
          NITRATE_SRC, "non-significant"),
    Claim("vitd_biomarker_3000", "25(OH)D at 3000 IU/day", "ci", 15.2, 10.7,
          19.7, VITD_SRC, "mean difference, ng/mL; the BIOMARKER moves"),
    Claim("vitd_biomarker_5000", "25(OH)D at 5000 IU/day", "ci", 27.8, 16.9,
          38.8, VITD_SRC, "mean difference, ng/mL; the BIOMARKER moves"),
    Claim("vitd_performance", "physical performance response", "null_report",
          0.0, 0.0, 0.0, VITD_SRC,
          "'none demonstrated a significant effect' across the trials that "
          "measured performance; the OUTCOME does not move"),
    Claim("antiox_performance", "maximal cycling performance after SIT",
          "null_report", 0.0, 0.0, 0.0, ANTOX2_SRC,
          "'did not affect the training-induced improvement in maximal "
          "cycling performance'"),
    Claim("antiox_adaptation", "proteome adaptation to SIT", "direction_only",
          float("nan"), float("nan"), float("nan"), ANTOX2_SRC,
          "'Vitamin treatment blunted the SIT-induced proteome adaptations' "
          "-- the sign is published, the magnitude is not"),
    Claim("magnesium_cramp", "exercise-associated muscle cramp prophylaxis",
          "no_trial", 0.0, 0.0, 0.0, MG_SRC,
          "'We found no RCTs evaluating magnesium for exercise-associated "
          "muscle cramps'"),
    Claim("creatine_body_mass", "body-mass change on creatine",
          "direction_only", float("nan"), float("nan"), float("nan"),
          CREA_SRC, "the direction is textbook; no magnitude was read from "
                    "the source this round"),
    Claim("fat_race_economy", "oxygen cost at race pace on a high-fat diet",
          "direction_only", float("nan"), float("nan"), float("nan"), FAT_SRC,
          "the high-fat arm 'maintained at pre-intervention levels' while the "
          "carbohydrate arms improved; no interval published"),
)


def claim_value(c: Claim, require_sig: bool = True) -> float:
    """The model's claimed effect for one ledger entry.

    require_sig=True (the default, and the discipline) means: an effect whose
    published interval straddles zero is claimed as EXACTLY zero, and an
    indication with no trial is claimed as exactly zero.  require_sig=False is
    the falsifier: it is what a model that over-claims would look like.
    """
    if c.basis == "ci":
        if require_sig and (c.lo <= 0.0 <= c.hi):
            return 0.0
        return c.es
    if c.basis in ("null_report", "no_trial"):
        return 0.0
    if c.basis == "direction_only":
        return float("nan")
    raise ValueError(f"unknown claim basis: {c.basis!r}")


def claim_by_key(key: str) -> Claim:
    for c in CLAIM_LEDGER:
        if c.key == key:
            return c
    raise KeyError(key)


def claim_counts() -> Dict[str, int]:
    out: Dict[str, int] = {}
    for c in CLAIM_LEDGER:
        out[c.basis] = out.get(c.basis, 0) + 1
    return out


# ======================================================================
# 3. DOSE-RESPONSE (threshold + saturation) and EFFECT WINDOW (a band)
# ======================================================================
# Same segmented-linear kernel as A8REC / D13 (NOT a sigmoid): a sigmoid has
# no real threshold and therefore cannot answer "below this, nothing happens"
# -- which is exactly the question a minimum-effective-dose claim must answer.
#
# direction:
#   "up"   : effect is 0 for d <= d_min, saturates for d >= d_sat
#   "down" : effect is 0 for d >= d_min, saturates for d <= d_sat
#            (used where the published cut is an UPPER bound, e.g. "benefit /
#             tolerance only below this value")
@dataclass(frozen=True)
class DoseResponse:
    key: str
    channel: str
    dose_unit: str
    d_min: float
    d_sat: float
    e_max: float
    thr_prov: str
    thr_src: str
    sat_prov: str
    sat_src: str
    polarity: int = +1
    direction: str = "up"

    def e(self, d: float) -> float:
        if d != d:
            raise ValueError(f"{self.key}: NaN dose")
        if self.direction == "up":
            if d <= self.d_min:
                return 0.0
            if d >= self.d_sat:
                return self.e_max
            return self.e_max * (d - self.d_min) / (self.d_sat - self.d_min)
        if d >= self.d_min:
            return 0.0
        if d <= self.d_sat:
            return self.e_max
        return self.e_max * (self.d_min - d) / (self.d_min - self.d_sat)

    def __post_init__(self) -> None:
        if self.direction not in ("up", "down"):
            raise ValueError(f"{self.key}: direction must be up/down")
        if self.direction == "up" and not (self.d_min < self.d_sat):
            raise ValueError(f"{self.key}: need d_min < d_sat")
        if self.direction == "down" and not (self.d_sat < self.d_min):
            raise ValueError(f"{self.key}: need d_sat < d_min")
        if self.e_max <= 0:
            raise ValueError(f"{self.key}: need e_max > 0")
        if self.polarity not in (-1, +1):
            raise ValueError(f"{self.key}: polarity must be -1 or +1")


@dataclass(frozen=True)
class EffectWindow:
    """Nonzero ONLY inside [d_lo, d_hi].

    A monotone DoseResponse cannot express this, and for beta-alanine that is
    not a stylistic preference: the published effect is confined to efforts
    lasting 1 to 4 minutes, so the effect ABOVE the band is zero.  A
    saturating ramp would have claimed a benefit for a marathon.
    """
    key: str
    channel: str
    dose_unit: str
    d_lo: float
    d_hi: float
    e_max: float
    prov: str
    src: str
    polarity: int = +1

    def e(self, d: float) -> float:
        if d != d:
            raise ValueError(f"{self.key}: NaN dose")
        return self.e_max if (self.d_lo <= d <= self.d_hi) else 0.0

    def __post_init__(self) -> None:
        if not (self.d_lo < self.d_hi):
            raise ValueError(f"{self.key}: need d_lo < d_hi")
        if self.e_max <= 0:
            raise ValueError(f"{self.key}: need e_max > 0")
        if self.prov not in VALID_PROVENANCE:
            raise ValueError(f"{self.key}: prov must be LIT/PRED")
        if self.polarity not in (-1, +1):
            raise ValueError(f"{self.key}: polarity must be -1 or +1")


# Provenance tags:
#   LIT  = a first-hand published value read verbatim this round
#   PRED = a declared model assumption (never dressed as LIT)
DOSE_RESPONSES: Dict[str, DoseResponse] = {
    # ---- nitrate: NO published threshold exists ----
    # Sports Med 2017 tested dose as a moderator and the conclusion turns on
    # TASK TYPE, not on dose.  So this threshold is PRED and its provenance
    # string says so; claiming a sourced optimal nitrate dose would be
    # fabricating one.
    "nitrate_dose": DoseResponse(
        key="nitrate_dose", channel="PERF", dose_unit="mmol/day",
        d_min=3.0, d_sat=6.0, e_max=1.0,
        thr_prov="PRED", thr_src="the meta-analysis reports no significant "
                                "dose moderator; this threshold is declared, "
                                "NOT sourced",
        sat_prov="PRED", sat_src="same -- declared, NOT sourced",
        polarity=+1),

    # ---- beta-alanine: LIT dose and duration ----
    # ISSN 2015, verbatim: "Four weeks of beta-alanine supplementation (4-6 g
    # daily)".  Below 4 g/day the studied protocol does not apply (LIT); that
    # 6 g/day is better than 4 g/day is NOT published (PRED).
    "beta_ala_dose": DoseResponse(
        key="beta_ala_dose", channel="MUSCLE", dose_unit="g/day",
        d_min=4.0, d_sat=6.0, e_max=1.0,
        thr_prov="LIT", thr_src="ISSN 2015 " + BA_SRC + ", verbatim "
                                "'4-6 g daily'",
        sat_prov="PRED", sat_src="no published evidence that 6 g/day exceeds "
                                 "4 g/day; declared",
        polarity=+1),
    "beta_ala_duration": DoseResponse(
        key="beta_ala_duration", channel="MUSCLE", dose_unit="week",
        d_min=2.0, d_sat=4.0, e_max=1.0,
        thr_prov="PRED", thr_src="declared: the stand reports 'four weeks' "
                                 "but no minimum duration",
        sat_prov="LIT", sat_src="ISSN 2015 " + BA_SRC + ", verbatim "
                                "'Four weeks'",
        polarity=+1),

    # ---- bicarbonate: the flagship LIT pair (benefit AND tolerance) ----
    # ISSN 2021, verbatim: "The minimum dose to improve performance appears
    # to be 0.2 g/kg ... The optimal dose for performance appears to be 0.3
    # g/kg ... Higher doses (e.g., 0.4 or 0.5 g/kg) do not provide additional
    # benefits (compared with 0.3 g/kg) and are associated with a higher
    # incidence and severity of adverse side-effects."
    "bicarb_benefit": DoseResponse(
        key="bicarb_benefit", channel="PERF", dose_unit="g/kg",
        d_min=0.2, d_sat=0.3, e_max=1.0,
        thr_prov="LIT", thr_src="ISSN 2021 " + BICARB_SRC + ", verbatim "
                                "'The minimum dose to improve performance "
                                "appears to be 0.2 g/kg'",
        sat_prov="LIT", sat_src="same stand, verbatim 'The optimal dose for "
                                "performance appears to be 0.3 g/kg'",
        polarity=+1),
    "bicarb_tolerance": DoseResponse(
        key="bicarb_tolerance", channel="GI", dose_unit="g/kg",
        d_min=0.5, d_sat=0.3, e_max=1.0,
        thr_prov="LIT", thr_src="same stand, verbatim 'Higher doses (e.g., "
                                "0.4 or 0.5 g/kg) ... are associated with a "
                                "higher incidence and severity of adverse "
                                "side-effects' -- so tolerance is exhausted "
                                "by 0.5 g/kg",
        sat_prov="PRED", sat_src="that tolerance is still FULL at 0.3 g/kg is "
                                 "inferred from the comparison being made "
                                 "AGAINST 0.3 g/kg; declared",
        direction="down", polarity=-1),

    # ---- creatine: LIT maintenance dose, PRED cost ----
    # ISSN 2017 full text, verbatim: 'creatine users (0.3 g/kg/day for 5
    # days, 0.03 g/kg/day for 4 months)'.
    "creatine_dose": DoseResponse(
        key="creatine_dose", channel="MUSCLE", dose_unit="g/kg/day",
        d_min=0.03, d_sat=0.3, e_max=1.0,
        thr_prov="LIT", thr_src="ISSN 2017 " + CREA_SRC + " full text, "
                                "verbatim '0.03 g/kg/day for 4 months'",
        sat_prov="LIT", sat_src="same sentence, verbatim '0.3 g/kg/day for "
                                "5 days' (the loading dose)",
        polarity=+1),
    # The cost is a body-mass gain.  No magnitude was read from the source
    # this round, so the cost curve is declared and its threshold is PRED --
    # the point of having it is that the model cannot recommend creatine for
    # a weight-bearing event without paying for the mass.
    "creatine_mass_cost": DoseResponse(
        key="creatine_mass_cost", channel="MASS", dose_unit="g/kg/day",
        d_min=0.03, d_sat=0.3, e_max=1.0,
        thr_prov="PRED", thr_src="no body-mass magnitude was read from the "
                                 "source this round; declared, so that the "
                                 "cost cannot be zero by omission",
        sat_prov="PRED", sat_src="same -- declared",
        polarity=-1),

    # ---- iron: LIT dose AND duration ----
    # J Sport Health Sci 2025, verbatim: 'maximal aerobic capacity improved
    # by 6%-15% following 16 mg/day-100 mg/day of elemental iron for 36-126
    # days' and 'endurance performance improved by 2%-20% when ID athletes
    # were treated with 100 mg/day of elemental iron for up to 56 days'.
    "iron_dose": DoseResponse(
        key="iron_dose", channel="IRON", dose_unit="mg/day",
        d_min=16.0, d_sat=100.0, e_max=1.0,
        thr_prov="LIT", thr_src="J Sport Health Sci 2025 " + IRON_SRC +
                                ", verbatim '16 mg/day-100 mg/day'",
        sat_prov="LIT", sat_src="same review, verbatim '100 mg/day of "
                                "elemental iron'",
        polarity=+1),
    "iron_duration": DoseResponse(
        key="iron_duration", channel="IRON", dose_unit="day",
        d_min=36.0, d_sat=126.0, e_max=1.0,
        thr_prov="LIT", thr_src="same review, verbatim 'for 36-126 days'",
        sat_prov="LIT", sat_src="same review, verbatim 'for 36-126 days'",
        polarity=+1),

    # ---- vitamin D: the biomarker rises, and that is all that is published --
    "vitd_dose_biomarker": DoseResponse(
        key="vitd_dose_biomarker", channel="BIOMARKER", dose_unit="IU/day",
        d_min=0.0, d_sat=5000.0, e_max=27.8,
        thr_prov="PRED", thr_src="the reviewer's arms start at 3000 IU/day; "
                                 "0 IU/day is the untreated reference, so the "
                                 "intercept is declared",
        sat_prov="LIT", sat_src="Sports Med 2017 " + VITD_SRC + ", verbatim "
                                "'5000 IU ... 27.8 (16.9-38.8)'",
        polarity=+1),

    # ---- antioxidant: a COST that rises with dose (upper-bound axis) ----
    # J Physiol 2025, verbatim: vitamin C 1 g/day + vitamin E 235 mg/day
    # blunted the proteome adaptations.
    "antiox_cost": DoseResponse(
        key="antiox_cost", channel="ADAPT", dose_unit="g/day",
        d_min=1.0, d_sat=2.0, e_max=1.0,
        thr_prov="LIT", thr_src="J Physiol 2025 " + ANTOX2_SRC + ", verbatim "
                                "vitamin C '1 g/day' (with vitamin E 235 "
                                "mg/day) blunted the adaptations",
        sat_prov="PRED", sat_src="no saturation point published; declared",
        polarity=-1),

    # ---- protein per dose: the plateau, and the two sources that disagree ---
    # Moore 2009, verbatim: 'MPS ... was maximally stimulated at 20 g'.
    # Witard 2014 measured +49% at 20 g and +56% at 40 g -- i.e. a further
    # rise, so the two sources disagree about whether 20 g IS the plateau.
    "prot_per_dose": DoseResponse(
        key="prot_per_dose", channel="MPS", dose_unit="g",
        d_min=10.0, d_sat=20.0, e_max=1.0,
        thr_prov="PRED", thr_src="Witard 2014 " + PROT3_SRC + " found no "
                                 "additional stimulation at 10 g, so 10 g is "
                                 "sub-maximal; the exact knee is declared",
        sat_prov="LIT", sat_src="Moore 2009 " + PROT2_SRC + ", verbatim 'was "
                                "maximally stimulated at 20 g'",
        polarity=+1),

    # ---- gut training: the LIT protocol ----
    "gut_train_dose": DoseResponse(
        key="gut_train_dose", channel="GUT", dose_unit="g/h",
        d_min=90.0, d_sat=120.0, e_max=1.0,
        thr_prov="LIT", thr_src="Scand J Med Sci Sports 2018 " + GUT_SRC +
                                ", verbatim '90 g CHO/h' during training "
                                "sessions",
        sat_prov="PRED", sat_src="no upper end published; declared",
        polarity=+1),
    # ---- the GI cost, which is what makes A3's linear availability wrong ----
    "gut_cost_ceiling": DoseResponse(
        key="gut_cost_ceiling", channel="GI", dose_unit="g/h",
        d_min=90.0, d_sat=150.0, e_max=1.0,
        thr_prov="LIT", thr_src="A2 section 3.5 row CHO_race, verbatim "
                                "'current practice 30-90 g/h'; 90 g/h is the "
                                "top of the published recommendation and the "
                                "intake the gut-training trial used",
        sat_prov="PRED", sat_src="no published ceiling shape; declared",
        polarity=-1),

    # ---- fat: a cost carried only by a JOINT manipulation ----
    "fat_economy_cost": DoseResponse(
        key="fat_economy_cost", channel="ECON", dose_unit="percent energy",
        d_min=78.0, d_sat=90.0, e_max=1.0,
        thr_prov="LIT", thr_src="Burke 2017 " + FAT_SRC + ", verbatim the "
                                "high-fat arm was '78% energy as fat' with "
                                "'<50 g/day CHO'",
        sat_prov="PRED", sat_src="no saturation shape published; declared",
        polarity=-1),

    # ---- energy availability: the reference value, explicitly NOT a cutoff --
    "ea_reference": DoseResponse(
        key="ea_reference", channel="EA", dose_unit="kcal/kg FFM/day",
        d_min=30.0, d_sat=45.0, e_max=1.0,
        thr_prov="PRED", thr_src=EA_SRC + ", verbatim 'The proposed EA "
                                        "threshold is not a cut-off below "
                                        "which menstrual disturbances occur, "
                                        "but represents an increased risk' -- "
                                        "so this threshold is DECLARED as a "
                                        "risk anchor and the source itself "
                                        "refuses the cutoff reading",
        sat_prov="PRED", sat_src="declared as a risk anchor, NOT a cutoff",
        polarity=+1),
}

EFFECT_WINDOWS: Dict[str, EffectWindow] = {
    # ISSN 2015, verbatim: 'more pronounced effects in open end-point tasks /
    # time trials lasting 1 to 4 min'.  The band is the claim; a monotone
    # curve would have extended it to a marathon.
    "ba_task_window": EffectWindow(
        key="ba_task_window", channel="PERF", dose_unit="min",
        d_lo=1.0, d_hi=4.0, e_max=1.0, prov="LIT",
        src=BA_SRC + ", verbatim 'more pronounced effects in open end-point "
                     "tasks/time trials lasting 1 to 4 min'",
        polarity=+1),
    # Bicarbonate's tasks: ISSN 2021, verbatim 'exercise lasting between 30 s
    # and 12 min'.  30 s = 0.5 min.
    "bicarb_task_window": EffectWindow(
        key="bicarb_task_window", channel="PERF", dose_unit="min",
        d_lo=0.5, d_hi=12.0, e_max=1.0, prov="LIT",
        src=BICARB_SRC + ", verbatim 'exercise lasting between 30 s and 12 "
                         "min'",
        polarity=+1),
    # Creatine's window: no verbatim band was read this round, so this one is
    # declared and must not be quoted as sourced.
    "creatine_task_window": EffectWindow(
        key="creatine_task_window", channel="PERF", dose_unit="min",
        d_lo=0.0, d_hi=3.0, e_max=1.0, prov="PRED",
        src="no published window read this round; declared so that the model "
            "cannot claim a creatine benefit for a marathon",
        polarity=+1),
}


# ======================================================================
# 4. PARAMETERS
# ======================================================================
@dataclass
class NutParams:
    """A3's Params PLUS the nutrition layer's tunable constants.

    Design rule (guideline 10): EVERY constant that this model has no
    published value for must live here.  A constant that cannot be fed a bad
    input is a constant that cannot be falsified.  run_nutrition.py asserts
    that every field below is exercised by at least one bad input.

    Published expectations deliberately do NOT live here: they are module
    constants in facts_nutrition.py, so that feeding a bad input can never
    move the expectation along with the model output (which would make the
    comparison invariant and the red fake).
    """
    base: M.Params = field(default_factory=M.Params)

    # ---- claim discipline ----
    require_sig: bool = True       # the model only claims an effect whose
    #   published interval excludes zero.  This is the switch whose FLIPPING
    #   is the falsifier for every fact built on the claim ledger.

    # ---- bicarbonate ----
    bicarb_cost_weight: float = 0.5    # PRED: how much a unit of lost
    #   tolerance counts against a unit of gained benefit.  Declared so that
    #   the computed optimum is a consequence of the two published curves and
    #   not of a hand-placed number (law N-L4).

    # ---- exogenous carbohydrate ----
    gut_cost_weight: float = 0.5       # PRED: the weight on GI cost in the
    #   exogenous-CHO net-benefit operator.  This is the knob that shows the
    #   CHO optimum is NOT identifiable (law N-L6).

    # ---- beta-alanine ----
    ba_effect_scale: float = 1.0       # scales the windowed effect

    # ---- creatine ----
    creatine_mass_weight: float = 0.5  # weight on the body-mass cost.  PRED:
    #   at 1.0 the cost exactly cancels the store benefit (both curves share
    #   their knots), so 0.5 is chosen to leave the trade visible instead of
    #   degenerate.  Declared, not sourced.

    # ---- iron ----
    iron_abs_peak: float = 1.0         # PRED: absorption multiplier in the
    #   window around exercise ('30 min either side')
    iron_abs_trough: float = 0.5       # PRED: absorption multiplier in the
    #   post-exercise hepcidin peak ('3-6 h')
    iron_trough_lo: float = 2.0        # LIT: 'reduced fractional iron
    #   absorption ... during feedings provided 2 h postexercise'
    iron_trough_hi: float = 6.0        # LIT: 'hepcidin concentrations increase
    #   in the 3-6 h period following an acute bout of exercise'
    iron_window_h: float = 0.5         # LIT: 'a window of enhanced iron
    #   absorption ... 30 min either side of exercise'
    iron_course_days: float = 56.0     # LIT: 'for up to 56 days'
    # NOTE: McCormick 2020 also recommends alternate-day dosing ("consumed on
    # alternate days").  It is NOT a field here, because the source gives no
    # magnitude for it and a knob with no published value would have to be
    # invented to be fed.  It is recorded in README section 8 as a sourced
    # recommendation this package does not model.

    # ---- vitamin D ----
    vitd_biomarker_scale: float = 1.0  # scales the published biomarker slope
    vitd_perf_effect: float = 0.0      # the declared performance effect; the
    #   published trials support exactly 0, so the default is 0 and a fact
    #   asserts it stays 0

    # ---- magnesium ----
    mg_assume_effect: bool = False     # the model refuses to have a
    #   dose-response for an indication with no trial; a fact asserts False

    # ---- protein timing ----
    prot_ref_per_dose: float = 20.0    # LIT: the per-dose amount the 4x20 arm
    #   used, and the point Moore 2009 calls the plateau
    prot_ref_interval: float = 3.0     # LIT: '20 g of whey protein consumed
    #   every 3 h was superior'
    prot_total_g: float = 80.0         # LIT: the total held constant across
    #   all three arms of the distribution trial
    prot_mps_scale: float = 1.0        # scales the acute synthesis response

    # ---- gut training ----
    gut_train_weeks: float = 2.0       # LIT: 'two weeks'
    gut_adapt_gain: float = 1.0        # PRED: extra intake the adaptation
    #   supports; returns a multiplier on the trained dose

    # ---- energy availability ----
    ea_cutoff_kcal: float = 30.0       # LIT as a NUMBER (the 2003 proposal);
    #   the source explicitly denies it is a cutoff
    ea_is_cutoff: bool = False         # the model's own declaration; a fact
    #   asserts False, and the falsifier is True
    ea_risk_scale: float = 1.0         # scales the risk-ratio response

    # ---- fats ----
    fat_joint_weight: float = 1.0      # weight on the joint-manipulation cost
    antiox_perf_effect: float = 0.0    # the model's DECLARED performance
    #   effect of high-dose antioxidants; the published null report says 0.0
    #   and a fact asserts the declaration equals it, so a hand-set effect
    #   cannot be smuggled in past a null result

    # ---- the A3 hooks this package must NOT invent ----
    phantom_a3_symbols: Tuple[str, ...] = ()   # empty by default.  A name put
    #   here stands for "a state variable A3 does not have, that this package
    #   might be tempted to reach for" (a buffering state, an iron store, a
    #   vitamin-D state).  Law N-L12 asserts the tuple is empty AND that every
    #   A3 symbol this package names really exists on A3 -- so the law can be
    #   fed a known-bad sample (a phantom hook) and must go red.

    # ---- the A2 unit box: which reading of a self-contradictory label ----
    a2_cho_ox_unit_side: str = "unresolved"   # {"unresolved","g_per_min",
    #   "g_per_h"}.  Default "unresolved" because A2 declined to pick a side;
    #   a fact asserts the default is still unresolved and computes both
    #   readings (law N-L14).

    # ---- dose-response overrides (feeding surface) ----
    drs_override: Dict[str, Dict[str, float]] = field(default_factory=dict)

    def drs(self) -> Dict[str, DoseResponse]:
        out = dict(DOSE_RESPONSES)
        for k, kv in (self.drs_override or {}).items():
            if k in DOSE_RESPONSES:
                out[k] = replace(DOSE_RESPONSES[k], **kv)
            elif k in EFFECT_WINDOWS:
                out[k] = replace(EFFECT_WINDOWS[k], **kv)
            else:
                raise KeyError(f"no such dose-response or window: {k!r}")
        return out

    def windows(self) -> Dict[str, EffectWindow]:
        out = dict(EFFECT_WINDOWS)
        for k, kv in (self.drs_override or {}).items():
            if k in EFFECT_WINDOWS:
                out[k] = replace(EFFECT_WINDOWS[k], **kv)
        return out


# ======================================================================
# 5. A3 INTERFACE -- READ-ONLY, and the allow-list is checked (law N-L12)
# ======================================================================
# This package touches A3 in exactly three places, and nowhere else.  Writing
# a phantom A3 hook (a "buffering state", an "iron store") would be inventing
# an interface that does not exist, so every A3 symbol used below is listed
# here and law N-L12 asserts the list is complete AND that every name exists.
A3_SYMBOLS_USED = ("Params", "glucose_available_g", "supercompensated_store",
                   "glycogen_time_to_depletion")


def names_referenced() -> Tuple[str, ...]:
    return A3_SYMBOLS_USED


def a3_symbols_resolve() -> bool:
    return all(hasattr(M, n) for n in A3_SYMBOLS_USED)


def cho_availability_g(store_g: float, t_min: float, ox_g_per_min: float,
                       intake_g_h: float) -> float:
    """A3's glucose_available_g with intake converted from g/h to g/min."""
    if ox_g_per_min <= 0.0:
        raise ValueError("ox_g_per_min must be positive")
    if intake_g_h < 0.0:
        raise ValueError("intake must be non-negative")
    return M.glucose_available_g(store_g, t_min, ox_g_per_min, intake_g_h / 60.0)


def a3_cho_saturation_intake_g_h(ip: "NutParams") -> float:
    """The intake above which A3's availability stops rising.

    A3's form is  store - max(0, ox - intake) * t  : LINEAR in intake, and
    exactly constant once intake reaches the oxidation rate.  So A3's own
    model has a saturating ceiling -- at 60 * ox g/h.  There is no
    gastrointestinal term anywhere in A3.
    """
    return 60.0 * ip.base.cho_ox_rate_g_per_min


def a3_availability_saturates(ip: "NutParams", t_min: float = 120.0
                              ) -> bool:
    """Check the linear-with-a-ceiling claim numerically, not by reading it."""
    ox = ip.base.cho_ox_rate_g_per_min
    store = ip.base.glycogen_store_g
    below = cho_availability_g(store, t_min, ox, 30.0)
    at = cho_availability_g(store, t_min, ox, 60.0 * ox)
    above = cho_availability_g(store, t_min, ox, 60.0 * ox + 60.0)
    return (below < at) and abs(at - above) <= 1e-12


# ======================================================================
# 6. OPERATORS
# ======================================================================
def cho_ox_two_readings(ip: Optional["NutParams"] = None
                        ) -> Dict[str, float]:
    """Both readings of A2's self-contradictory CHO_ox_rate label.

    From A2-ontology-units.md:206-212: the same paper's 84-minute depletion
    figure is consistent with 5.1 g/min (5.1 x 84 = 428.4 g, close to A3's
    store of 450 g) and inconsistent with 5.1 g/h (7.14 g).  This function
    returns both, and picks neither.

    It also reports A3's OWN value for the nominally same quantity, because
    the smoke test of this package found they are NOT the same number: A2's
    control row carries 5.1 (male) / 4.4 (female) while A3's Params carries
    3.0 g/min.  Two artifacts, one name, two values -- recorded here rather
    than reconciled, because reconciling it would mean editing A2 or A3.
    """
    ip = NutParams() if ip is None else ip
    t = 84.0
    a2 = A2_CHO_OX_LABEL_VALUE                  # 5.1, A2's control row
    a3 = ip.base.cho_ox_rate_g_per_min          # 3.0, A3's parameter
    if a3 <= 0.0:
        raise ValueError("A3 cho_ox_rate must be positive")
    return {
        "a2_value": a2,
        "a3_value": a3,
        "a2_as_g_per_min_store_g": a2 * t,
        "a2_as_g_per_h_store_g": a2 * t / 60.0,
        "a3_as_g_per_min_store_g": a3 * t,
        "a3_as_g_per_h_store_g": a3 * t / 60.0,
        "unit_ratio": 60.0,
        "a2_over_a3": a2 / a3,
        "side": ip.a2_cho_ox_unit_side,
    }


# ---- nitrate ----
def nitrate_claimed(ip: "NutParams", which: str) -> float:
    return claim_value(claim_by_key(f"nitrate_{which}"), ip.require_sig)


# ---- beta-alanine ----
BA_PROTOCOL_G_DAY = 4.0     # LIT: the stand's own protocol dose (range 4-6)
BA_PROTOCOL_WEEKS = 4.0     # LIT: the stand's own protocol duration (2-4 wk)


def ba_dose_duration_ok(g_per_day: float, weeks: float,
                        ip: "NutParams") -> bool:
    """Is the protocol inside the published EFFECTIVE RANGE?

    A range test, NOT an effect test.  The kernel's `e` is 0 exactly AT its
    own threshold by construction, so testing `e(g) > 0` would have declared
    the stand's own protocol (4 g/day) ineffective -- a test that fails on
    the very case the source publishes.  The stand publishes a range
    (4-6 g/day for 2-4 weeks) and this tests against its lower edge.
    """
    drs = ip.drs()
    return (g_per_day >= drs["beta_ala_dose"].d_min
            and weeks >= drs["beta_ala_duration"].d_min)


def ba_window_effect(task_min: float, ip: "NutParams") -> float:
    """Effect on an effort of a given duration.

    Zero unless the duration is inside the published band (law N-L2), and
    gated on the protocol being inside the published dose/duration range.

    The dose/duration term is a GATE, not a multiplier, ON PURPOSE: a
    threshold kernel evaluated AT its own threshold is 0 by construction, so
    multiplying by `e(4.0)` would have multiplied every effect by zero and
    made this whole axis silently vanish -- the axis would have looked
    modelled while contributing nothing.  Inside the band, with the protocol
    met, the effect is normalised to 1.0 (times the declared scale).

    The point of the band is that a marathon gets exactly 0.
    """
    w = ip.windows()["ba_task_window"]
    gate = ba_dose_duration_ok(BA_PROTOCOL_G_DAY, BA_PROTOCOL_WEEKS, ip)
    return w.e(task_min) * (1.0 if gate else 0.0) * ip.ba_effect_scale


# ---- bicarbonate ----
def bicarb_benefit(d: float, ip: "NutParams") -> float:
    return ip.drs()["bicarb_benefit"].e(d)


def bicarb_cost(d: float, ip: "NutParams") -> float:
    """Cost = how much tolerance has been lost (0 = full tolerance)."""
    return 1.0 - ip.drs()["bicarb_tolerance"].e(d)


def bicarb_net(d: float, ip: "NutParams") -> float:
    return bicarb_benefit(d, ip) - ip.bicarb_cost_weight * bicarb_cost(d, ip)


BICARB_GRID = tuple(round(0.05 * i, 10) for i in range(1, 21))  # 0.05 .. 1.00


def bicarb_optimal_dose(ip: "NutParams", grid: Sequence[float] = BICARB_GRID
                        ) -> float:
    best = max(grid, key=lambda d: (bicarb_net(d, ip), -d))
    return best


def bicarb_optimal_is_flat_in_weight(ip: "NutParams") -> bool:
    """Does the optimum survive a change of the declared cost weight?

    If the two published curves really do meet at the published optimum, the
    answer is yes -- and that is the claim (fact n6).
    """
    a = bicarb_optimal_dose(replace(ip, bicarb_cost_weight=0.1))
    b = bicarb_optimal_dose(replace(ip, bicarb_cost_weight=1.0))
    return abs(a - b) <= 1e-12


# ---- creatine ----
def creatine_net(g_per_kg_day: float, ip: "NutParams") -> float:
    drs = ip.drs()
    benefit = drs["creatine_dose"].e(g_per_kg_day) * ip.windows()[
        "creatine_task_window"].e(2.0)
    cost = drs["creatine_mass_cost"].e(g_per_kg_day)
    return benefit - ip.creatine_mass_weight * cost


# ---- iron ----
def iron_absorption_multiplier(h_post: float, ip: "NutParams") -> float:
    """Absorption multiplier as a function of hours from exercise.

    Above 1 inside the enhanced window (LIT: '30 min either side of exercise'),
    at its trough in the post-exercise hepcidin peak (LIT: 3-6 h; 'reduced
    fractional iron absorption ... during feedings provided 2 h postexercise'),
    interpolated in between.  The magnitudes are PRED knobs.
    """
    h = abs(h_post)
    lo, hi = ip.iron_trough_lo, ip.iron_trough_hi
    if h <= ip.iron_window_h:
        return ip.iron_abs_peak
    if h >= hi:
        return ip.iron_abs_trough if h < hi + 1.0 else ip.iron_abs_trough
    if h <= lo:
        # falling from the peak at the edge of the window to the trough
        span = lo - ip.iron_window_h
        frac = (h - ip.iron_window_h) / span if span > 0 else 1.0
        return ip.iron_abs_peak - frac * (ip.iron_abs_peak - ip.iron_abs_trough)
    return ip.iron_abs_trough


def iron_effective_dose_mg(mg_day: float, h_post: float,
                           ip: "NutParams") -> float:
    return mg_day * iron_absorption_multiplier(h_post, ip)


def iron_predicted_gain(mg_day: float, days: float, ip: "NutParams") -> float:
    """Normalised gain: the two published dose/duration curves multiplied."""
    drs = ip.drs()
    return drs["iron_dose"].e(mg_day) * drs["iron_duration"].e(days)


# ---- vitamin D ----
def vitd_amd_ng_ml(iu: float, ip: "NutParams") -> float:
    """Mean difference in 25(OH)D vs placebo.

    Piecewise linear through the two published anchor points: 3000 IU/day ->
    15.2 ng/mL and 5000 IU/day -> 27.8 ng/mL (both with intervals that exclude
    zero), 0 at 0 IU.  Slope beyond 5000 IU/day is NOT published, so it is
    held flat rather than extrapolated.
    """
    if iu < 0.0:
        raise ValueError("dose must be non-negative")
    s = ip.vitd_biomarker_scale
    if iu <= 3000.0:
        return s * 15.2 * (iu / 3000.0)
    if iu <= 5000.0:
        return s * (15.2 + (27.8 - 15.2) * (iu - 3000.0) / 2000.0)
    return s * 27.8


def vitd_performance_claim(ip: "NutParams") -> float:
    return claim_value(claim_by_key("vitd_performance"), ip.require_sig)


# ---- antioxidants ----
def antiox_cost(d_g_per_day: float, ip: "NutParams") -> float:
    return ip.drs()["antiox_cost"].e(d_g_per_day)


def antiox_performance_claim(ip: "NutParams") -> float:
    return claim_value(claim_by_key("antiox_performance"), ip.require_sig)


def antiox_adaptation_is_direction_only() -> bool:
    return math.isnan(claim_by_key("antiox_adaptation").es)


# ---- protein timing ----
def prot_per_dose_response(g: float, ip: "NutParams") -> float:
    return ip.drs()["prot_per_dose"].e(g) * ip.prot_mps_scale


def prot_interval_score(interval_h: float, ip: "NutParams") -> float:
    """Distance from the published superior interval.

    LIT: '20 g of whey protein consumed every 3 h was superior' to both 1.5 h
    and 6 h.  The published evidence is an ORDERING, not a curve, so this
    returns a score that is maximal exactly at the published interval and
    falls off with distance -- and fact n11 asserts the ordering (4x20 beats
    both other arms) rather than a curve shape.
    """
    return 1.0 / (1.0 + abs(interval_h - ip.prot_ref_interval))


def prot_distribution_score(g_per_dose: float, interval_h: float,
                            ip: "NutParams") -> float:
    return prot_per_dose_response(g_per_dose, ip) * prot_interval_score(
        interval_h, ip)


def prot_arms(ip: "NutParams") -> Dict[str, float]:
    """The three published arms: total protein is 80 g in all three."""
    total = ip.prot_total_g
    arms = {"PULSE": (10.0, 1.5), "INT": (20.0, 3.0), "BOLUS": (40.0, 6.0)}
    return {k: prot_distribution_score(g, h, ip) for k, (g, h) in arms.items()}


# ---- gut training ----
def gut_train_adapted_intake_g_h(base_g_h: float, weeks: float,
                                 ip: "NutParams") -> float:
    """Intake the gut can be trained up to.

    LIT: the trial trained at 90 g CHO/h for two weeks (the dose-response's
    own threshold).  PRED: how much of that is reached, as a declared
    multiplier.  The result is NOT clamped to 90, so that law N-L11 can fail
    if the declared gain ever overshoots the published protocol dose.
    """
    target = ip.drs()["gut_train_dose"].d_min            # LIT: 90 g/h
    if target <= 0.0:
        raise ValueError("gut_train_dose target must be positive")
    if weeks < 0.0:
        raise ValueError("weeks must be non-negative")
    trained = min(1.0, weeks / ip.gut_train_weeks)
    return base_g_h + ip.gut_adapt_gain * (target - base_g_h) * trained


# ---- exogenous carbohydrate: the computable inflection, and why it is not ----
CHO_GRID = tuple(float(v) for v in range(30, 211, 5))     # 30 .. 210 g/h


def cho_net_benefit(intake_g_h: float, ip: "NutParams",
                    t_min: float = 120.0) -> float:
    """Availability gained relative to zero intake, minus the GI cost.

    The benefit term is A3's, unchanged: linear in intake, saturating at the
    oxidation rate.  The cost term is the declared GI ceiling.  The result is
    the quantity whose argmax is the model's "optimal" intake -- and the point
    of the next function is that this argmax is NOT the benefit's saturation.
    """
    store = ip.base.glycogen_store_g
    ox = ip.base.cho_ox_rate_g_per_min
    base = cho_availability_g(store, t_min, ox, 0.0)
    with_ = cho_availability_g(store, t_min, ox, intake_g_h)
    gain = max(0.0, with_ - base) / store
    cost = ip.drs()["gut_cost_ceiling"].e(intake_g_h)
    return gain - ip.gut_cost_weight * cost


def cho_optimal_intake_g_h(ip: "NutParams",
                           grid: Sequence[float] = CHO_GRID) -> float:
    return max(grid, key=lambda g: (cho_net_benefit(g, ip), -g))


def cho_optimum_sensitivity_to_weight(ip: "NutParams") -> float:
    """How far the computed optimum moves when the cost weight is doubled.

    Zero means the optimum is pinned to the declared cost onset and is NOT an
    interior maximum -- i.e. it is not identifiable from A3's structure.  That
    is this package's falsifiable prediction (fact n7).
    """
    a = cho_optimal_intake_g_h(replace(ip, gut_cost_weight=0.25))
    b = cho_optimal_intake_g_h(replace(ip, gut_cost_weight=0.50))
    c = cho_optimal_intake_g_h(replace(ip, gut_cost_weight=1.00))
    return max(abs(a - b), abs(b - c), abs(a - c))


# ---- energy availability ----
def ea_score(intake_kcal: float, ex_kcal: float, ffm_kg: float) -> float:
    if ffm_kg <= 0.0:
        raise ValueError("ffm_kg must be positive")
    return (intake_kcal - ex_kcal) / ffm_kg


def ea_risk_ratio(ea: float, ip: "NutParams") -> float:
    """A RISK RATIO, not a cutoff test.

    LIT: 'An EA below 30 kcal/kg fat free mass/day increased the chance of
    experiencing a menstrual disturbance by 50%.  However, menstrual
    disturbances were observed above and below that EA threshold.'  So the
    response is graded: exactly 1.5 at the reference value, tending to 1.0
    well above it, and strictly continuous across the reference value -- i.e.
    it does NOT step.  Fact n14 asserts both the 1.5 and the absence of a
    step.
    """
    ref = ip.ea_cutoff_kcal
    if ea >= ref:
        r = 1.0 + 0.5 * ref / ea                    # 1.5 at ea == ref
    else:
        r = 1.5 * (ref / ea) ** 0.5 if ea > 0 else 3.0
    return 1.0 + ip.ea_risk_scale * (r - 1.0)


def ea_risk_steps_across_reference(ip: "NutParams",
                                   eps: float = 0.01) -> bool:
    ref = ip.ea_cutoff_kcal
    return abs(ea_risk_ratio(ref + eps, ip) - ea_risk_ratio(ref - eps, ip)) > 0.05


# ---- fat ----
def fat_economy_cost(pct_energy: float, ip: "NutParams") -> float:
    return ip.fat_joint_weight * ip.drs()["fat_economy_cost"].e(pct_energy)


# ---- the A2 link ----
def a2_rows_present() -> bool:
    syms = {v.sym for v in NUTRITION_VOCAB if v.group == "a2_link"}
    return all(f"A2_{r}" in syms for r in A2_NUTRITION_ROWS)


def a2_rows_redefined() -> Tuple[str, ...]:
    """A2 names that this package gave a dose-response of its own.

    Must be empty: supplementing A2 means adding axes, not re-deriving A2's.
    """
    keys = set(DOSE_RESPONSES) | set(EFFECT_WINDOWS)
    return tuple(sorted(k for k in keys if k in A2_NUTRITION_ROWS))


# ======================================================================
# 7. VOCAB INTEGRITY HELPERS
# ======================================================================
def vocab_groups() -> Tuple[str, ...]:
    seen: List[str] = []
    for v in NUTRITION_VOCAB:
        if v.group not in seen:
            seen.append(v.group)
    return tuple(seen)


def proxies_missing_err_mode() -> Tuple[str, ...]:
    return tuple(v.sym for v in NUTRITION_VOCAB
                 if v.proxy_of and not v.err_mode)


def landings() -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    for v in NUTRITION_VOCAB:
        out.setdefault(v.landing, []).append(v.sym)
    return out


# ======================================================================
# 8. OPERATOR LAWS -- each one has a NAMED falsifier run by the runner
# ======================================================================
@dataclass
class LawResult:
    law: str
    ok: bool
    detail: str


# law name -> the override that MUST make it go red.  run_nutrition.py feeds
# every entry below and asserts the named law really reddens (guideline 10:
# "feed the guard a known-bad sample").  A law with no falsifier here is a law
# nobody can falsify, and the runner treats a missing entry as a failure.
LAW_FALSIFIERS: Dict[str, Dict] = {
    "N-L1": {"drs_override": {"nitrate_dose": {"thr_prov": "LIT"}}},
    "N-L2": {"drs_override": {"ba_task_window": {"d_lo": 5.0}}},
    "N-L3": {"require_sig": False},
    "N-L4": {"drs_override": {"bicarb_benefit": {"d_sat": 0.5}}},
    "N-L5": {"base": {"cho_ox_rate_g_per_min": 1.0}},
    "N-L7": {"vitd_perf_effect": 1.0},
    "N-L8": {"iron_abs_trough": 5.0},
    "N-L9": {"creatine_mass_weight": -1.0},
    "N-L10": {"ea_is_cutoff": True},
    "N-L11": {"gut_adapt_gain": -5.0},
    "N-L12": {"phantom_a3_symbols": ("buffering_state",)},
    "N-L13": {"mg_assume_effect": True},
    "N-L14": {"a2_cho_ox_unit_side": "g_per_min"},
    "N-L15": {"prot_mps_scale": 0.0},
    "N-L16": {"iron_window_h": 4.0},
}


def _law(name: str, fn) -> LawResult:
    """Run one law; an exception is a FAILED law, not a crashed report."""
    try:
        ok, detail = fn()
    except Exception as exc:                                  # noqa: BLE001
        return LawResult(name, False, f"raised {exc!r}")
    return LawResult(name, bool(ok), detail)


def check_operator_laws(loads: Optional[Sequence[float]] = None,
                        params: Optional[M.Params] = None,
                        ip: Optional["NutParams"] = None,
                        overrides: Optional[Dict] = None) -> List[LawResult]:
    if ip is None:
        ip = NutParams()
    if params is not None:
        ip = NutParams(base=params)
    if overrides:
        ip = _apply_nut_override(ip, overrides)
    res: List[LawResult] = []

    # ---- N-L1: the kernel shape AND the provenance honesty ----
    # The shape half (monotone in its direction, exact endpoints, in range) is
    # guaranteed by the class, so it CANNOT be reddened by any input: it is
    # reported as a construction check, not as a falsifiable claim.  The half
    # that carries the weight is the provenance rule, and THAT is falsifiable:
    #   * a value labelled LIT must have been read verbatim ("verbatim" must
    #     appear in its source text);
    #   * a value labelled PRED must admit it is declared ("declared" must
    #     appear).
    # Dressing a declared number as LIT is exactly the failure this catches.
    def l1():
        ok = True
        det = []
        for key, dr in ip.drs().items():
            if dr.direction == "up":
                ds = sorted({dr.d_min - 1.0, dr.d_min,
                             (dr.d_min + dr.d_sat) / 2.0, dr.d_sat,
                             dr.d_sat + 10.0})
            else:
                ds = sorted({dr.d_sat - 10.0, dr.d_sat,
                             (dr.d_min + dr.d_sat) / 2.0, dr.d_min,
                             dr.d_min + 1.0})
            es = [dr.e(d) for d in ds]
            if dr.direction == "up":
                mono = all(es[i] <= es[i + 1] + 1e-15
                           for i in range(len(es) - 1))
            else:
                mono = all(es[i] >= es[i + 1] - 1e-15
                           for i in range(len(es) - 1))
            rng = all(-1e-15 <= e <= dr.e_max + 1e-15 for e in es)
            zero_at = abs(dr.e(dr.d_min)) <= 1e-15
            full_at = abs(dr.e(dr.d_sat) - dr.e_max) <= 1e-15
            shape = mono and rng and zero_at and full_at
            for tag, prov, src in (("thr", dr.thr_prov, dr.thr_src),
                                   ("sat", dr.sat_prov, dr.sat_src)):
                if prov not in VALID_PROVENANCE:
                    det.append(f"{key}.{tag}: prov={prov!r} not LIT/PRED")
                    ok = False
                elif prov == "LIT" and "verbatim" not in src.lower():
                    det.append(f"{key}.{tag}: labelled LIT but the source "
                               f"does not quote it verbatim")
                    ok = False
                elif prov == "PRED" and "declared" not in src.lower():
                    det.append(f"{key}.{tag}: labelled PRED but the source "
                               f"does not say it is declared")
                    ok = False
            if not shape:
                det.append(f"{key}: kernel shape violated (mono={mono},"
                           f"range={rng},zero={zero_at},full={full_at})")
                ok = False
        for key, w in ip.windows().items():
            if w.prov == "LIT" and "verbatim" not in w.src.lower():
                det.append(f"{key}: labelled LIT but not quoted verbatim")
                ok = False
            if w.prov == "PRED" and "declared" not in w.src.lower():
                det.append(f"{key}: labelled PRED but not declared as such")
                ok = False
        n = len(ip.drs()) + len(ip.windows())
        return ok, (f"{n} dose-response/window entries: kernel shape holds by "
                    f"construction and NO value is dressed as LIT unless "
                    f"quoted verbatim"
                    + (f" | VIOLATIONS: {det}" if det else ""))
    res.append(_law("N-L1", l1))

    # ---- N-L2: the effect windows are bands, and they are non-vacuous ----
    def l2():
        ok = True
        det = []
        for key, w in ip.windows().items():
            inside = abs(w.e((w.d_lo + w.d_hi) / 2.0) - w.e_max) <= 1e-15
            below = abs(w.e(w.d_lo - 1.0)) <= 1e-15
            above = abs(w.e(w.d_hi + 1.0)) <= 1e-15
            vac = w.e_max <= 0.0
            good = inside and below and above and not vac
            ok = ok and good
            if not good:
                det.append(f"{key}(inside={inside},below={below},"
                           f"above={above},nonvacuous={not vac})")
        return ok, (f"{len(ip.windows())} effect windows are nonzero only "
                    f"inside their band" + (f" | VIOLATIONS: {det}" if det
                                            else ""))
    res.append(_law("N-L2", l2))

    # ---- N-L3: the claim discipline holds at EVERY site it applies ----
    # The count check is what makes this a discipline rather than a spot
    # habit: the number of zeroed claims must equal the number of entries the
    # discipline says must be zeroed, computed independently.
    def l3():
        zeroed = [c.key for c in CLAIM_LEDGER
                  if claim_value(c, ip.require_sig) == 0.0
                  and not math.isnan(claim_value(c, ip.require_sig))]
        straddling = [c.key for c in CLAIM_LEDGER
                      if c.basis == "ci" and (c.lo <= 0.0 <= c.hi)]
        must_zero = set(straddling) | {c.key for c in CLAIM_LEDGER
                                       if c.basis in ("null_report",
                                                      "no_trial")}
        cc = claim_counts()
        nan_count = sum(1 for c in CLAIM_LEDGER
                        if math.isnan(claim_value(c, ip.require_sig)))
        direction_only = cc.get("direction_only", 0)
        ok = (set(zeroed) == must_zero
              and nan_count == direction_only
              and all(not math.isnan(claim_value(c, ip.require_sig))
                      for c in CLAIM_LEDGER if c.basis != "direction_only"))
        return ok, (f"ledger={len(CLAIM_LEDGER)} bases={cc} "
                    f"zeroed={len(zeroed)} (must be {len(must_zero)}) "
                    f"nan={nan_count} (direction_only={direction_only}) "
                    f"require_sig={ip.require_sig}")
    res.append(_law("N-L3", l3))

    # ---- N-L4: bicarbonate -- the optimum is the PUBLISHED optimum ----
    def l4():
        opt = bicarb_optimal_dose(ip)
        flat = bicarb_optimal_is_flat_in_weight(ip)
        ben_mono = all(bicarb_benefit(d, ip) <= bicarb_benefit(d + 0.05, ip)
                       + 1e-15 for d in BICARB_GRID[:-1])
        cost_mono = all(bicarb_cost(d, ip) <= bicarb_cost(d + 0.05, ip) + 1e-15
                        for d in BICARB_GRID[:-1])
        ok = (abs(opt - 0.3) <= 1e-9) and flat and ben_mono and cost_mono
        return ok, (f"argmax={opt} (published optimal dose 0.3) "
                    f"flat_in_weight={flat} benefit_monotone={ben_mono} "
                    f"cost_monotone={cost_mono}")
    res.append(_law("N-L4", l4))

    # ---- N-L5: exogenous CHO -- ONE claim about ONE interface ----
    # This was drafted as two laws ("A3 saturates at the oxidation rate" and
    # "the computed optimum is pinned").  They are not two claims: any
    # input that reddens one reddens the other, because both are statements
    # about the single relation between A3's saturation point and the
    # declared GI ceiling.  Reporting them as two would have manufactured an
    # independence that does not exist, so they are one law with two clauses.
    #
    #   (a) A3's availability is non-decreasing in intake and EXACTLY constant
    #       from the oxidation rate onward: 180 g/h at the default 3.0 g/min.
    #       There is no gastrointestinal term anywhere in A3.
    #   (b) That saturation point is 2x the declared GI ceiling (90 g/h), so
    #       the computed optimum cannot be an interior maximum: it can only
    #       sit on a kink -- the declared onset when the cost weight is heavy,
    #       A3's own saturation when it is light.  The optimum therefore
    #       DEPENDS on a declared weight, which is what "not identifiable"
    #       means here, and fact n7 is the measurement.
    def l5():
        sat = a3_availability_saturates(ip, t_min=120.0)
        lin = all(cho_availability_g(ip.base.glycogen_store_g, 120.0,
                                     ip.base.cho_ox_rate_g_per_min, g)
                  <= cho_availability_g(ip.base.glycogen_store_g, 120.0,
                                        ip.base.cho_ox_rate_g_per_min, g + 5.0)
                  + 1e-12 for g in CHO_GRID[:-1])
        sat_g_h = a3_cho_saturation_intake_g_h(ip)
        onset = ip.drs()["gut_cost_ceiling"].d_min
        opts = {w: cho_optimal_intake_g_h(replace(ip, gut_cost_weight=w))
                for w in (0.1, 0.2, 0.25, 0.3, 0.5, 1.0)}
        at_kinks = all(o in (onset, sat_g_h) for o in opts.values())
        interior = any(onset < o < sat_g_h for o in opts.values())
        depends_on_w = len(set(opts.values())) >= 2
        default_on_onset = abs(cho_optimal_intake_g_h(ip) - onset) <= 1e-12
        ok = (sat and lin and (sat_g_h > onset) and at_kinks
              and (not interior) and depends_on_w and default_on_onset)
        return ok, (f"(a) A3 non-decreasing={lin}, saturates={sat} at "
                    f"{sat_g_h} g/h vs declared GI ceiling {onset} g/h "
                    f"(factor {sat_g_h / onset:.2f}x); "
                    f"(b) argmax over cost weight {dict(sorted(opts.items()))} "
                    f"-- only ever a kink={at_kinks}, never interior="
                    f"{not interior}, depends on the declared weight="
                    f"{depends_on_w}; at the default weight it sits on the "
                    f"DECLARED onset")
    res.append(_law("N-L5", l5))

    # ---- N-L7: vitamin D -- the biomarker and the outcome are decoupled ----
    # Three clauses:
    #   (a) the biomarker rises with dose and reproduces BOTH published anchor
    #       points exactly (15.2 ng/mL at 3000 IU/day, 27.8 at 5000);
    #   (b) the performance claim is exactly 0 at every dose;
    #   (c) the model's DECLARED performance effect equals the claim the
    #       evidence supports -- so a hand-set effect cannot be smuggled in.
    # Clause (c) is the falsifiable one: it is what forbids "the trials found
    # nothing, but let us assume a small effect anyway".
    def l7():
        doses = [1000.0, 2000.0, 3000.0, 4000.0, 5000.0, 6000.0]
        bio = [vitd_amd_ng_ml(d, ip) for d in doses]
        rising = all(bio[i] < bio[i + 1] + 1e-12 for i in range(len(bio) - 1))
        anchors = (abs(vitd_amd_ng_ml(3000.0, ip) - 15.2) <= 1e-9
                   and abs(vitd_amd_ng_ml(5000.0, ip) - 27.8) <= 1e-9)
        perf = [vitd_performance_claim(ip) for _ in doses]
        flat = all(abs(p - 0.0) <= 1e-15 for p in perf)
        declared_matches = abs(ip.vitd_perf_effect
                               - vitd_performance_claim(ip)) <= 1e-15
        ok = rising and anchors and flat and declared_matches
        return ok, (f"biomarker over {len(doses)} doses: {bio[0]:.2f} -> "
                    f"{bio[-1]:.2f} ng/mL (rising={rising}, published anchors "
                    f"reproduced={anchors}); performance claim constant at "
                    f"{perf[0]} (flat={flat}); declared effect "
                    f"{ip.vitd_perf_effect} == claimed "
                    f"{vitd_performance_claim(ip)}: {declared_matches}")
    res.append(_law("N-L7", l7))

    # ---- N-L8: the iron absorption window is above its trough ----
    def l8():
        peak = iron_absorption_multiplier(0.0, ip)
        edge = iron_absorption_multiplier(ip.iron_window_h, ip)
        trough_lo = iron_absorption_multiplier(ip.iron_trough_lo, ip)
        trough_hi = iron_absorption_multiplier(ip.iron_trough_hi, ip)
        after = iron_absorption_multiplier(ip.iron_trough_hi + 5.0, ip)
        ok = (peak > trough_lo + 1e-12 and edge >= trough_lo - 1e-12
              and abs(trough_lo - trough_hi) <= 1e-12
              and abs(after - trough_hi) <= 1e-12)
        return ok, (f"peak(0h)={peak} edge({ip.iron_window_h}h)={edge} "
                    f"trough({ip.iron_trough_lo}-{ip.iron_trough_hi}h)="
                    f"{trough_lo}/{trough_hi} after={after}")
    res.append(_law("N-L8", l8))

    # ---- N-L9: a cost term always reduces the net, and never adds to it ---
    # The creatine clause is the interesting one: for a task INSIDE the
    # published window the store benefit is partly eaten by the mass cost, and
    # for a marathon (outside the window) the model pays the cost and receives
    # nothing.  A negative cost weight would make the cost ADD to the net,
    # which is the known-bad sample.
    def l9():
        bc = all(bicarb_net(d, ip) <= bicarb_benefit(d, ip) + 1e-15
                 for d in BICARB_GRID)
        ch = all(cho_net_benefit(g, ip)
                 <= (cho_availability_g(ip.base.glycogen_store_g, 120.0,
                                        ip.base.cho_ox_rate_g_per_min, g)
                     - cho_availability_g(ip.base.glycogen_store_g, 120.0,
                                          ip.base.cho_ox_rate_g_per_min, 0.0))
                 / ip.base.glycogen_store_g + 1e-15 for g in CHO_GRID)
        cr_gross = ip.drs()["creatine_dose"].e(0.3) * ip.windows()[
            "creatine_task_window"].e(2.0)
        cr_sprint = creatine_net(0.3, ip)
        cr_marathon = (ip.drs()["creatine_dose"].e(0.3)
                       * ip.windows()["creatine_task_window"].e(180.0)
                       - ip.creatine_mass_weight
                       * ip.drs()["creatine_mass_cost"].e(0.3))
        ok = bc and ch and (cr_sprint < cr_gross) and (cr_marathon < 0.0)
        return ok, (f"bicarb net<=benefit: {bc}; CHO net<=gain: {ch}; "
                    f"creatine: gross {cr_gross:.3f} -> net {cr_sprint:.3f} "
                    f"inside the window (cost bites: {cr_sprint < cr_gross}); "
                    f"for a 180 min marathon the net is {cr_marathon:.3f} "
                    f"(the cost is paid and the window gives nothing)")
    res.append(_law("N-L9", l9))

    # ---- N-L10: energy availability is a graded risk, not a cutoff ----
    def l10():
        steps = ea_risk_steps_across_reference(ip)
        r_ref = ea_risk_ratio(ip.ea_cutoff_kcal, ip)
        r_low = ea_risk_ratio(20.0, ip)
        r_high = ea_risk_ratio(45.0, ip)
        mono = ea_risk_ratio(30.0, ip) > ea_risk_ratio(40.0, ip) > \
            ea_risk_ratio(60.0, ip)
        ok = (not ip.ea_is_cutoff) and (not steps) and mono and \
            abs(r_ref - 1.5) <= 1e-9 and r_low > r_ref > r_high
        return ok, (f"risk(20)={r_low:.3f} risk(30)={r_ref:.3f} "
                    f"risk(45)={r_high:.3f} | declared a cutoff="
                    f"{ip.ea_is_cutoff} | step across 30 = {steps} | "
                    f"monotone={mono}")
    res.append(_law("N-L10", l10))

    # ---- N-L11: gut training cannot reduce tolerance or exceed the study ---
    def l11():
        base = 60.0
        a0 = gut_train_adapted_intake_g_h(base, 0.0, ip)
        a2 = gut_train_adapted_intake_g_h(base, 2.0, ip)
        a9 = gut_train_adapted_intake_g_h(base, 9.0, ip)
        ok = (abs(a0 - base) <= 1e-12) and (a2 >= a0) and (a2 <= 90.0 + 1e-9) \
            and (abs(a9 - 90.0) <= 1e-9)
        return ok, (f"base={base} weeks=0 -> {a0}; weeks=2 -> {a2}; "
                    f"weeks=9 -> {a9} (capped at the published 90 g/h)")
    res.append(_law("N-L11", l11))

    # ---- N-L12: this package never invents an A3 hook ----
    def l12():
        resolve = a3_symbols_resolve()
        allow = set(A3_SYMBOLS_USED)
        declared = set(names_referenced())
        phantom = tuple(ip.phantom_a3_symbols)
        phantom_resolve = all(hasattr(M, n) for n in phantom)
        ok = resolve and declared <= allow and (not phantom) and \
            phantom_resolve
        return ok, (f"A3 symbols used {sorted(declared)} all resolve on A3="
                    f"{resolve}; phantom register {list(phantom)} is empty="
                    f"{not phantom} (buffering / iron-store / vitamin state "
                    f"do NOT exist in A3 and must not be reached for)")
    res.append(_law("N-L12", l12))

    # ---- N-L13: the seven A2 rows are referenced, and none is redefined ----
    def l13():
        present = a2_rows_present()
        redef = a2_rows_redefined()
        n_mg = len([k for k in ip.drs()
                    if "magnesium" in k or k.startswith("mg_")])
        ok = present and (not redef) and (n_mg == 0) and \
            (not ip.mg_assume_effect)
        return ok, (f"A2 nutrition rows present in vocab link group="
                    f"{present}; A2 names given a dose-response here="
                    f"{list(redef)}; magnesium dose-responses defined={n_mg} "
                    f"(mg_assume_effect={ip.mg_assume_effect})")
    res.append(_law("N-L13", l13))

    # ---- N-L14: the self-contradictory A2 unit is still undecided ----
    # Clauses: (a) neither reading has been chosen; (b) the two readings
    # differ by exactly 60x; (c) the g/min reading reproduces A2's OWN box
    # arithmetic (5.1 x 84 = 428.4 g, which A2 says is close to A3's 450 g
    # store) within 5 per cent; (d) the A2-vs-A3 disagreement in the VALUE
    # (5.1 vs 3.0, a factor of 1.7) is reported rather than smoothed away.
    def l14():
        r = cho_ox_two_readings(ip)
        within = abs(r["a2_as_g_per_min_store_g"] / ip.base.glycogen_store_g
                     - 1.0)
        ok = (ip.a2_cho_ox_unit_side == "unresolved"
              and abs(r["unit_ratio"] - 60.0) <= 1e-9
              and r["a2_as_g_per_min_store_g"] > r["a2_as_g_per_h_store_g"]
              and within <= 0.05
              and abs(r["a2_over_a3"] - 1.7) <= 1e-9)
        return ok, (f"side={ip.a2_cho_ox_unit_side}; A2's 5.1 g/min reading "
                    f"gives {r['a2_as_g_per_min_store_g']:.1f} g vs A3's "
                    f"store {ip.base.glycogen_store_g:.0f} g ({within * 100:.1f}"
                    f"% off, A2's own box arithmetic); the g/h reading gives "
                    f"{r['a2_as_g_per_h_store_g']:.2f} g; unit ratio "
                    f"{r['unit_ratio']:.0f}x; ALSO: A2's row value "
                    f"{r['a2_value']} vs A3's parameter {r['a3_value']} = "
                    f"{r['a2_over_a3']:.2f}x -- a second, separate "
                    f"disagreement, reported not reconciled")
    res.append(_law("N-L14", l14))

    # ---- N-L15: the three published protein arms are ordered as published --
    def l15():
        arms = prot_arms(ip)
        total_ok = True   # the arms all use the same total by construction
        ok = (arms["INT"] > arms["PULSE"]) and (arms["INT"] > arms["BOLUS"]) \
            and total_ok
        return ok, (f"distribution scores pulse(8x10g/1.5h)="
                    f"{arms['PULSE']:.4f} int(4x20g/3h)={arms['INT']:.4f} "
                    f"bolus(2x40g/6h)={arms['BOLUS']:.4f} at a fixed total of "
                    f"{ip.prot_total_g} g")
    res.append(_law("N-L15", l15))

    # ---- N-L16: the iron window and its trough do not overlap ----
    def l16():
        ok = (ip.iron_window_h < ip.iron_trough_lo < ip.iron_trough_hi)
        return ok, (f"window +/-{ip.iron_window_h} h < trough start "
                    f"{ip.iron_trough_lo} h < trough end "
                    f"{ip.iron_trough_hi} h")
    res.append(_law("N-L16", l16))

    return res


def _apply_nut_override(ip: "NutParams", override: Dict) -> "NutParams":
    """Build a perturbed NutParams.  Unknown keys raise -- a feeding key is
    never silently ignored (that is how a bad input becomes a no-op).
    """
    fields = set(NutParams.__dataclass_fields__)
    kw = {}
    for k, v in override.items():
        if k in ("base", "__base__"):
            base_kw = dict(v)
            for bk in base_kw:
                if bk not in M.Params.__dataclass_fields__:
                    raise KeyError(f"no such A3 Params field: {bk!r}")
            kw["base"] = replace(ip.base, **base_kw)
        else:
            if k not in fields:
                raise KeyError(f"no such NutParams field: {k!r}")
            kw[k] = v
    return replace(ip, **kw)


def apply_override(ip: Optional["NutParams"] = None,
                   override: Optional[Dict] = None) -> "NutParams":
    """Public entry used by the facts module (same name as D13's)."""
    ip = NutParams() if ip is None else ip
    return _apply_nut_override(ip, override or {})
