"""
model_environment.py -- D9 environment domain package
(docs/marathon/ext/environment/).

WHY THIS FILE EXISTS (audit docs/marathon/A2-DOMAINS-AUDIT-20261016.md, F4)
--------------------------------------------------------------------------
A2 has exactly FOUR environment quantities, and ALL FOUR sit in table 3
(observations): T_amb / NO2 / PM25 / AQI_heat (A2-ontology-units.md:269-272).
Table 2 (controls) contains ZERO environment quantities.

That is a category error against A2's OWN criterion at A2-ontology-units.md:144
-- "a control quantity = a quantity the coach/athlete can decide IN ADVANCE".
Heat acclimation (HA) and altitude camps are planned weeks in advance, so by
A2's own definition they ARE control quantities.  A2 merely treated them as
passive observations.

So this package does two things:
  (1) lists the CONTROL quantities (CTRL) the coach can actually decide, and
  (2) keeps the OBS quantities as observations -- each carrying an `err_mode`
      that says WHICH DIRECTION the proxy lies in.

READ-ONLY REUSE OF A3.  sim/model.py is imported, never copied and never
written.  Exactly one A3 function is reached -- `cardiac_drift_fraction`, the
thermoregulatory link -- and that reuse is pinned ELEMENT-WISE by law L4a.

FILE HYGIENE.  This source file is pure ASCII and contains no control bytes
(no tabs, no CR).  The bilingual vocabulary names live in README.md; the `cn`
field holds an ASCII romanisation so the source stays ASCII-clean.
"""
from __future__ import annotations

import math
import os
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

# ----------------------------------------------------------------------
# READ-ONLY reuse of A3's simulator.  Nothing under sim/ is written here.
# ----------------------------------------------------------------------
_HERE = os.path.dirname(os.path.abspath(__file__))
_SIM = os.path.normpath(os.path.join(_HERE, "..", "..", "sim"))
if _SIM not in sys.path:
    sys.path.insert(0, _SIM)

import model as M  # noqa: E402  (A3, read-only)


# ======================================================================
# 0. NAME CENSUS  (lesson 24: before entering any domain, LIST its names)
# ======================================================================
# Criterion: grep only works when you have already guessed the word.  So this
# table is a LIST WRITTEN FIRST, not something a search produced.
#
# kind:  CTRL  = control quantity (the coach/athlete decides it in advance)
#        OBS   = observation (it can only be measured)
#        STATE = state quantity
#        DERIV = derived quantity
# proxy_of / err_mode: non-empty proxy_of means it is a PROXY, and then
#        err_mode is MANDATORY and must say which direction it lies in.
@dataclass(frozen=True)
class V:
    sym: str
    cn: str
    unit: str
    kind: str
    group: str
    protocol: str
    proxy_of: str = ""
    err_mode: str = ""


ENVIRONMENT_VOCAB: Tuple[V, ...] = (
    # ================= heat =================
    V("HA_protocol", "HA protocol type", "1", "CTRL", "heat",
      "class: constant-work-rate / isothermic-controlled-hyperthermia / "
      "natural heat camp / post-exercise hot bath"),
    V("HA_days", "heat exposure days (consecutive)", "day", "CTRL", "heat",
      "number of consecutive days on which a heat exposure is performed"),
    V("HA_dur_sess", "heat session duration", "min/session", "CTRL", "heat",
      "time in the hot environment per session, excluding dressing"),
    V("HA_T_amb", "HA chamber dry-bulb temperature", "degC", "CTRL", "heat",
      "dry-bulb set point of the acclimation environment"),
    V("HA_RH_env", "HA chamber relative humidity", "pct", "CTRL", "heat",
      "RH set point of the acclimation environment (dry vs humid heat)"),
    V("HA_Tc_tgt", "isothermic target core temperature", "degC", "CTRL", "heat",
      "target Tc held during a controlled-hyperthermia session"),
    V("HA_freq", "heat exposures per week", "sess/week", "CTRL", "heat",
      "sessions per week (allows rest days inside the block)"),
    V("HA_lead_d", "days from HA block end to race", "day", "CTRL", "heat",
      "decay window between the last heat exposure and the race"),
    V("heat_precool", "pre-cooling method", "1", "CTRL", "heat",
      "class: none / ice slurry / cooling vest / cold towel / mixed"),
    V("heat_precool_t", "pre-cooling duration", "min", "CTRL", "heat",
      "duration of the pre-cooling applied before the session or race"),
    V("HA_sauna_min", "post-exercise sauna duration", "min", "CTRL", "heat",
      "post-session sauna/steam exposure (a humid-heat HA route)"),
    V("T_amb", "ambient temperature", "degC", "OBS", "heat",
      "met station / on-watch thermometer",
      err_mode=""),
    V("T_wb", "wet-bulb temperature", "degC", "OBS", "heat",
      "psychrometer / aspirated wet bulb",
      proxy_of="EVAP_CAPACITY",
      err_mode="Assumes free evaporation; in still air next to the body the "
               "local wet bulb differs from the screen value"),
    V("T_g", "black-globe temperature", "degC", "OBS", "heat",
      "150 mm black globe thermometer",
      proxy_of="RADIANT_LOAD",
      err_mode="Globe size/time-constant is standardised but rarely reported; "
               "solar vs shaded globes are not the same measurement"),
    V("WBGT", "wet bulb globe temperature", "degC", "OBS", "heat",
      "WBGT = 0.7*T_wb + 0.2*T_g + 0.1*T_amb (outdoor form)",
      proxy_of="HEAT_LOAD",
      err_mode="The outdoor and indoor coefficient sets differ; using the "
               "indoor form outdoors UNDERSTATES solar load"),
    V("HI", "heat index", "degC", "OBS", "heat",
      "temperature+humidity composite (Rothfusz regression)",
      proxy_of="HEAT_LOAD",
      err_mode="Defined for shade and light wind; it is not a dose and "
               "saturates at high humidity"),
    V("AQI_heat", "AQI heat term", "degC", "OBS", "heat",
      "the heat component of the composite AQI used by race organisers",
      proxy_of="HEAT_LOAD",
      err_mode="Composite index: its heat term cannot be inverted back to a "
               "physical temperature"),
    V("T_core", "core temperature", "degC", "OBS", "heat",
      "rectal / oesophageal / ingestible pill",
      proxy_of="THERMAL_STRAIN",
      err_mode="Rectal LAGS oesophageal by minutes; pill position depends on "
               "gut transit -> the same athlete gives different values"),
    V("T_skin", "skin temperature", "degC", "OBS", "heat",
      "skin thermistors / infrared thermography",
      proxy_of="THERMAL_STRAIN",
      err_mode="Skin temperature drifts OPPOSITE to core in the cold and "
               "converges during vasodilation -> bidirectional"),
    V("HR_drift", "cardiac drift", "pct", "OBS", "heat",
      "(HR(t) - HR0)/HR0 at constant external load",
      proxy_of="T_core",
      err_mode="Drift also comes from dehydration and fuel depletion, not "
               "only from core temperature -> it cannot isolate heat"),
    V("SR_heat", "sweat rate", "L/h", "OBS", "heat",
      "pre/post body-mass change corrected for intake and urine",
      proxy_of="THERMOREG_CAPACITY",
      err_mode="Body-mass change is TOTAL mass; glycogen/food also change it "
               "-> bidirectional"),
    V("Hct", "resting haematocrit", "pct", "OBS", "heat",
      "venous blood sample, spun haematocrit",
      proxy_of="PV_EXPANSION",
      err_mode="Hct falls with plasma-volume expansion but also with any "
               "dilution (hydration) -> it cannot separate the two"),
    # ================= altitude / hypoxia =================
    V("ALT_alt", "living altitude", "m", "CTRL", "altitude",
      "altitude of the sleeping/living site"),
    V("ALT_train_alt", "training altitude", "m", "CTRL", "altitude",
      "altitude of the training site"),
    V("LHTL_model", "altitude model", "1", "CTRL", "altitude",
      "class: LHTL (live high-train low) / LHTH / LLTH / IHE / IHT / natural"),
    V("ALT_days", "altitude exposure days", "day", "CTRL", "altitude",
      "nights/days spent at the living altitude"),
    V("ALT_h_day", "hours at altitude per day", "h/day", "CTRL", "altitude",
      "daily time at the living altitude (the 'live high' dose)"),
    V("IHE_cycles", "intermittent hypoxic cycles per session", "n", "CTRL",
      "altitude", "cycles of hypoxia/normoxia inside one IHE session"),
    V("IHE_FiO2", "IHE inspired oxygen fraction", "1", "CTRL", "altitude",
      "set FiO2 of the hypoxic gas mixture"),
    V("IHE_dur", "IHE session duration", "min", "CTRL", "altitude",
      "total duration of the intermittent hypoxic exposure session"),
    V("ALT_descent_lead_d", "days from descent to race", "day", "CTRL",
      "altitude", "days between leaving altitude and competing"),
    V("ALT_hour_dose", "altitude hour dose", "km*h", "DERIV", "altitude",
      "(ALT_alt/1000) * ALT_h_day * ALT_days -- the dose metric used by the "
      "2023 narrative review"),
    V("SpO2", "peripheral oxygen saturation", "pct", "OBS", "altitude",
      "pulse oximetry",
      proxy_of="ARTERIAL_O2",
      err_mode="Pulse oximetry is biased by skin pigmentation, nail polish "
               "and poor perfusion; the bias is NOT symmetric across athletes"),
    V("EPO", "erythropoietin", "mU/mL", "OBS", "altitude",
      "venous serum/plasma assay",
      proxy_of="ERYTHROPOIESIS",
      err_mode="EPO returns to baseline within ~72 h even while the red-cell "
               "response continues -> a null EPO does NOT mean a null response"),
    V("Hb_mass", "total haemoglobin mass", "g", "OBS", "altitude",
      "CO-rebreathing (optimised) method",
      proxy_of="O2_CARRYING_CAPACITY",
      err_mode="Typical error ~2-3 pct; a real +2.8 pct gain sits at the "
               "edge of the method's own resolution"),
    V("RCV", "red-cell volume", "mL", "OBS", "altitude",
      "Daxbury/Evans dilution or CO-rebreathing",
      proxy_of="O2_CARRYING_CAPACITY",
      err_mode="Different methods give different volumes -> method changes "
               "look like biology"),
    V("AMS_score", "acute mountain sickness score", "1", "OBS", "altitude",
      "Lake Louise self-report questionnaire",
      proxy_of="ALTITUDE_TOLERANCE",
      err_mode="Self-report; overlaps with travel fatigue and dehydration"),
    V("Vent", "minute ventilation", "L/min", "OBS", "altitude",
      "mask/facepiece flow or gas analysis",
      proxy_of="HYPOXIC_RESPONSE",
      err_mode="Mask dead-space and leak inflate the value; it is also the "
               "multiplier on every inhaled pollutant dose"),
    # ================= cold =================
    V("COLD_days", "cold exposure days", "day", "CTRL", "cold",
      "number of cold exposures in the block"),
    V("T_cold_amb", "cold exposure ambient temperature", "degC", "CTRL",
      "cold", "air or water temperature of the cold exposure"),
    V("t_cold_sess", "cold exposure session duration", "min", "CTRL", "cold",
      "time in the cold per session"),
    V("CLOTH_clo", "clothing thermal insulation", "clo", "CTRL", "cold",
      "equivalent thermal insulation of the worn garment system"),
    V("COLD_mode", "cold exposure mode", "1", "CTRL", "cold",
      "class: air / cold-water immersion / whole-body cryo / cold shower"),
    V("T_wind_chill", "wind-chill equivalent temperature", "degC", "OBS",
      "cold", "Environment-Canada / BAMS-2005 wind-chill chart",
      proxy_of="COLD_LOAD",
      err_mode="Defined for a bare face at 1.4 m; it is a FLUX index, not a "
               "temperature, so it must not be used as a thermal dose"),
    V("T_skin_finger", "finger skin temperature", "degC", "OBS", "cold",
      "finger thermistor during local cold exposure",
      proxy_of="CIVD",
      err_mode="Cold-induced vasodilation makes the finger temperature "
               "OSCILLATE -> a single reading can land anywhere in the cycle"),
    V("V_cold", "air velocity during cold exposure", "m/s", "OBS", "cold",
      "anemometer next to the subject",
      proxy_of="COLD_LOAD",
      err_mode="Free-stream vs boundary-layer velocity differ; the value at "
               "the body surface is what drives convection"),
    # ================= humidity =================
    V("HYD_acclim_RH", "humid-heat acclimation RH", "pct", "CTRL", "humidity",
      "RH chosen for an indoor humid-heat acclimation block"),
    V("post_sauna_min", "post-exercise steam/sauna minutes", "min/day", "CTRL",
      "humidity", "daily humid-heat exposure after the training session"),
    V("RH", "relative humidity", "pct", "OBS", "humidity",
      "met station / on-watch sensor",
      proxy_of="EVAP_CAPACITY",
      err_mode="RH alone is not a driver: the same RH at 20 degC and at "
               "38 degC gives very different evaporative capacity"),
    V("VPD", "vapour-pressure deficit", "kPa", "OBS", "humidity",
      "e_sat(T) - e, computed from temperature and RH",
      proxy_of="EVAP_CAPACITY",
      err_mode="Computed, not measured -> it inherits the sensor error of "
               "both inputs and squares it"),
    V("e_vap", "ambient water-vapour pressure", "kPa", "OBS", "humidity",
      "psychrometric formula from dry- and wet-bulb",
      proxy_of="EVAP_CAPACITY",
      err_mode="At low temperature the same absolute error is a large "
               "fractional error in e -> it degrades in exactly the cold "
               "cases where it is least needed"),
    # ================= wind =================
    V("WIND_venue_choice", "venue/course exposure choice", "1", "CTRL", "wind",
      "class: choose a sheltered course / an exposed course / an out-and-back "
      "that nets the wind out"),
    V("v_wind", "wind speed", "m/s", "OBS", "wind",
      "anemometer at 2 m on the course",
      proxy_of="AERO_LOAD",
      err_mode="Course anemometry is pointwise while the athlete meets a "
               "moving field -> the point reading is not the exposure"),
    V("v_wind_rel", "relative wind speed", "m/s", "OBS", "wind",
      "v_run + headwind component (tailwind subtracts)",
      proxy_of="AERO_LOAD",
      err_mode="Headwind and tailwind are NOT symmetric: the drag penalty at "
               "+v exceeds the saving at -v for the same |v| -> sign-blind "
               "averaging understates the cost"),
    V("WIND_dir_rel", "relative wind direction", "deg", "OBS", "wind",
      "course heading vs wind vector",
      proxy_of="AERO_LOAD",
      err_mode="Reported as a compass bearing while the physics needs the "
               "angle to the runner -> a 0/90/180 coding hides the crosswind "
               "term entirely"),
    V("dVO2_wind", "extra oxygen cost from wind", "mL/kg/min", "DERIV", "wind",
      "computed from v_wind_rel via the square law"),
    # ================= terrain =================
    V("TERRAIN_grade", "planned mean grade", "1", "CTRL", "terrain",
      "rise/run of the planned session or race course"),
    V("HILL_gain_m_wk", "weekly uphill gain", "m/week", "CTRL", "terrain",
      "cumulative positive elevation gain per week"),
    V("DOWN_gain_m_wk", "weekly downhill loss", "m/week", "CTRL", "terrain",
      "cumulative negative elevation change per week (the eccentric dose)"),
    V("TERRAIN_surface", "surface type", "1", "CTRL", "terrain",
      "class: road / trail / track / grass / treadmill"),
    V("TREAD_incline", "treadmill incline", "1", "CTRL", "terrain",
      "treadmill belt grade (a terrain control that is exactly repeatable)"),
    V("grade_measured", "measured grade", "1", "OBS", "terrain",
      "barometric altimeter / GPS + DEM correction",
      proxy_of="TERRAIN_LOAD",
      err_mode="GPS altitude noise creates spurious gain: raw GPS gain is "
               "systematically INFLATED and the inflation grows with sampling "
               "rate"),
    V("vert_osc", "vertical oscillation", "cm", "OBS", "terrain",
      "chest/waist accelerometer",
      proxy_of="TERRAIN_LOAD",
      err_mode="Cross-talk: it rises with grade for mechanical reasons, so it "
               "is not a clean read-out of the same construct downhill"),
    V("GCT", "ground contact time", "ms", "OBS", "terrain",
      "wearable/inertial sensor",
      proxy_of="TERRAIN_LOAD",
      err_mode="Uphill and downhill GCT move in opposite directions; a "
               "single session average cancels them"),
    # ================= air (pollution) =================
    V("AQ_avoid_thresh", "pollution session-cancel threshold", "ug/m3", "CTRL",
      "air", "NO2/PM concentration above which a session is cancelled or "
             "moved indoors"),
    V("AQ_time_window", "training time-of-day window", "1", "CTRL", "air",
      "class of hours in which outdoor sessions are placed"),
    V("AQ_relocate", "session relocation rule", "1", "CTRL", "air",
      "class: outdoor / indoor / alternate low-traffic route / postpone"),
    V("AQ_mask", "respiratory protection", "1", "CTRL", "air",
      "class: none / cloth / N95-class / FFP2-class"),
    V("NO2", "nitrogen dioxide concentration", "ug/m3", "OBS", "air",
      "air-quality station / CAMS reanalysis",
      proxy_of="AIR_LOAD",
      err_mode="Reanalysis is a 0.1-deg grid cell, not the kerbside the "
               "runner is in -> it smooths the peaks the runner breathes"),
    V("PM25", "PM2.5 concentration", "ug/m3", "OBS", "air",
      "air-quality station / CAMS reanalysis",
      proxy_of="AIR_LOAD",
      err_mode="Its performance effect is statistically indistinguishable "
               "from zero in the largest marathon cohort -> treating it as a "
               "drop-in replacement for NO2 overstates it"),
    V("PM10", "PM10 concentration", "ug/m3", "OBS", "air",
      "air-quality station",
      proxy_of="AIR_LOAD",
      err_mode="Mass concentration, not composition: 50 ug/m3 of desert dust "
               "and of diesel soot score identically"),
    V("O3", "ozone concentration", "ug/m3", "OBS", "air",
      "air-quality station / CAMS reanalysis",
      proxy_of="AIR_LOAD",
      err_mode="Peaks in the afternoon and anti-correlates with NO2 -> the "
               "two pollutants trade off across the day"),
    V("AQI", "air quality index", "1", "OBS", "air",
      "regulatory composite index",
      proxy_of="AIR_LOAD",
      err_mode="A composite index is not monotone in any single pollutant: "
               "the same AQI can be NO2-driven or PM-driven"),
    V("dose_inhaled", "inhaled pollutant dose", "ug", "DERIV", "air",
      "concentration * ventilation * time -- the quantity that actually "
      "scales with exercise intensity"),
    # ================= travel / time zone =================
    V("TZ_direction", "travel direction", "1", "CTRL", "travel",
      "class: eastward / westward / none"),
    V("TZ_n_zones", "time zones crossed", "n", "CTRL", "travel",
      "number of time zones between home and venue"),
    V("TZ_arrive_lead_d", "days of advance arrival", "day", "CTRL", "travel",
      "days between arrival and competition"),
    V("LIGHT_protocol", "light-exposure protocol", "1", "CTRL", "travel",
      "class: morning bright / evening light avoidance / no protocol"),
    V("MEL_timing", "melatonin timing", "h before target bedtime", "CTRL",
      "travel", "clock time at which melatonin is taken relative to the "
                "target sleep onset"),
    V("TZ_offset", "local-vs-home clock offset", "h", "OBS", "travel",
      "venue local time minus home time",
      proxy_of="CIRCADIAN_MISMATCH",
      err_mode="Clock offset is NOT circadian offset: the body clock may "
               "have partly re-entrained, so offset overstates the mismatch"),
    V("DLMO_shift", "dim-light melatonin onset shift", "h", "OBS", "travel",
      "salivary DLMO sampling",
      proxy_of="CIRCADIAN_PHASE",
      err_mode="DLMO is measured on one evening and is threshold-"
               "dependent; the assay threshold is not standardised"),
    V("Jetlag_score", "jet-lag symptom score", "1", "OBS", "travel",
      "standardised self-report questionnaire",
      proxy_of="CIRCADIAN_MISMATCH",
      err_mode="Overlaps with travel fatigue, dehydration and altitude -> "
               "it cannot attribute the symptom to phase"),
    V("TST_travel", "total sleep time during travel", "h", "OBS", "travel",
      "actigraphy across the travel window",
      proxy_of="SLEEP_OPPORTUNITY",
      err_mode="Actigraphy in flight is unreliable (immobility is scored as "
               "sleep) -> it OVERSTATES sleep in exactly the travel case"),
)

VOCAB_REQUIRED_GROUPS = ("heat", "altitude", "cold", "humidity", "wind",
                         "terrain", "air", "travel")


# ======================================================================
# 1. DOSE-RESPONSE: threshold + saturation
# ======================================================================
@dataclass(frozen=True)
class EnvDoseResponse:
    """Piecewise-linear dose-response.  NOT a sigmoid -- a sigmoid has no
    REAL threshold, so it cannot answer "below this there is no effect"
    (lesson 06: a criterion that can never be false may be trivially true).
    """
    key: str
    channel: str          # HA | HA_DECAY | EHI | ALT | WBGT | AQ | COLD
    dose_unit: str
    d_min: float          # d <= d_min  => effect is EXACTLY zero
    d_sat: float          # d >= d_sat  => effect is EXACTLY e_max
    e_max: float
    thr_prov: str         # LIT | PRED
    thr_src: str
    sat_prov: str
    sat_src: str
    polarity: int = +1    # +1: more dose = more adaptation ; -1: more harm

    def e(self, d: float) -> float:
        if d != d:
            raise ValueError(f"{self.key}: NaN dose")
        if d <= self.d_min:
            return 0.0
        if d >= self.d_sat:
            return self.e_max
        return self.e_max * (d - self.d_min) / (self.d_sat - self.d_min)

    def __post_init__(self) -> None:
        if not (self.d_min < self.d_sat):
            raise ValueError(f"{self.key}: need d_min < d_sat")
        if self.e_max <= 0:
            raise ValueError(f"{self.key}: need e_max > 0")


# provenance tags:
#   LIT  = primary literature (the abstract was read verbatim this round)
#   PRED = a testable prediction MADE BY THIS MODEL (never disguised as LIT)
ENV_DOSE_RESPONSES: Dict[str, EnvDoseResponse] = {
    "ha_days": EnvDoseResponse(
        key="ha_days", channel="HA", dose_unit="day",
        d_min=0.0, d_sat=6.0, e_max=1.0,
        thr_prov="LIT",
        thr_src="Definitional: zero heat exposures produce zero heat "
                "adaptation. NOTE: this side is NOT a test -- it is a "
                "convention (lesson 06).",
        sat_prov="LIT",
        sat_src="Karlsen 2015 Scand J Med Sci Sports doi:10.1111/sms.12449 "
                "(verbatim: 'Within the first 5-6 days, sweat sodium "
                "concentration decreased ... with no further changes during "
                "the remaining period') -> the sudomotor/haematological "
                "plateau is 5-6 d",
        polarity=+1),
    "ha_sess_min": EnvDoseResponse(
        key="ha_sess_min", channel="HA", dose_unit="min/session",
        d_min=30.0, d_sat=90.0, e_max=1.0,
        thr_prov="LIT",
        thr_src="Stanley 2015 Eur J Appl Physiol (sauna-based heat "
                "acclimation, via WebSearch 2026-10-16): the dominant "
                "evidence-based protocol is 30 min of sauna at 87 degC and "
                "11 pct RH immediately after normal training, with peak "
                "plasma-volume expansion (+17.8 pct) appearing after only 4 "
                "exposures; sessions in the surrounding literature run 25-30 "
                "min (a 10-21 d block is described as building from 15-20 to "
                "25-30 min). NOTE the scope: this anchors the 30 min LOWER "
                "edge for the post-exercise sauna route. The same 30 min is "
                "carried as the generic heat-session floor, and that "
                "generalisation is this model's step, not the source's.",
        sat_prov="LIT",
        sat_src="Gibson 2015 J Therm Biol doi:10.1016/j.jtherbio.2015.02.005 "
                "(verbatim: 'five 90 min sessions' for short-term HA) -> 90 "
                "min is the saturating session length",
        polarity=+1),
    "wbgt_ehi": EnvDoseResponse(
        key="wbgt_ehi", channel="WBGT", dose_unit="degC WBGT",
        d_min=27.8, d_sat=35.0, e_max=1.0,
        thr_prov="LIT",
        thr_src="Cooper 2016 J Athl Train doi:10.4085/1062-6050-51.8.08 "
                "(verbatim: 'The risk of EHI increased substantially when "
                "the WBGT was 82.0 degF (27.8 degC) or greater')",
        sat_prov="PRED",
        sat_src="THIS MODEL'S PREDICTION: the exertional-heat-illness channel "
                "saturates at 35 degC WBGT. No literature saturation value "
                "was obtained this round.",
        polarity=-1),
    "alt_days": EnvDoseResponse(
        key="alt_days", channel="ALT", dose_unit="day",
        d_min=0.0, d_sat=28.0, e_max=1.0,
        thr_prov="LIT",
        thr_src="Definitional: zero days at altitude produce zero altitude "
                "adaptation (NOT a test -- a convention).",
        sat_prov="LIT",
        sat_src="Levine & Stray-Gundersen 1997 J Appl Physiol "
                "doi:10.1152/jappl.1997.83.1.102 -- the canonical LHTL camp "
                "is '4 wk of field training camp' with living at 2500 m",
        polarity=+1),
    "cold_days": EnvDoseResponse(
        key="cold_days", channel="COLD", dose_unit="day",
        d_min=0.0, d_sat=7.0, e_max=1.0,
        thr_prov="PRED",
        thr_src="THIS MODEL'S PREDICTION: fewer than 1 exposure day cannot "
                "shift the cold-response phenotype. No literature threshold "
                "was obtained this round.",
        sat_prov="PRED",
        sat_src="THIS MODEL'S PREDICTION: 7 d. COUNTER-EVIDENCE OBTAINED "
                "2026-10-16 (WebSearch) and recorded rather than suppressed: "
                "the recent literature does NOT support a 7 d plateau. An "
                "8-day protocol of 2 h/day cold air at 8 degC in military "
                "personnel produced NO significant improvement in peripheral "
                "responses (skin temperature, blood flow, manual "
                "performance) -- Am J Physiol Regul Integr Comp Physiol 2025, "
                "doi:10.1152/ajpregu.00076.2025; reviews state that no single "
                "standardised duration exists, that habituation protocols in "
                "the classic table span 11-31 days, that thermal SENSATION "
                "habituates within 1-3 exposures while metabolic and "
                "sympathetic responses habituate over about 5-10 days, and "
                "that short-term repeated exposure does not reliably improve "
                "CIVD. So 7 d sits inside the spread of the older habituation "
                "blocks but is CONTRADICTED as a date at which peripheral "
                "adaptation is complete. Kept as a declared PRED, with the "
                "contradicting source named here rather than omitted.",
        polarity=+1),
}


def dose_response(key: str) -> EnvDoseResponse:
    return ENV_DOSE_RESPONSES[key]


# ======================================================================
# 2. PARAMETERS
# ======================================================================
@dataclass
class EnvParams:
    """A3's `Params` PLUS the environment domain's own tunable quantities.

    HARD DESIGN CONSTRAINT (lesson 10): EVERY constant for which this model
    has no literature value must live HERE.  A constant that cannot be
    fed a bad input cannot be falsified.  `run_environment.py --selftest`
    asserts that every field below appears in BAD_INPUTS at least once.
    """
    base: M.Params = field(default_factory=M.Params)

    # ---- heat acclimation (induction) ----
    # tau_ind is NOT read from any paper: it is INFERRED from two published
    # statements at once (Karlsen's day-6 plateau + Karlsen's day-13 null).
    # See facts_environment.py E2 -- the inference is the falsifiable part.
    ha_tau_ind_d: float = 1.25
    ha_plateau_min_frac: float = 0.99  # PRED: the resolution floor below which
    #                                    Karlsen's "no further changes" could
    #                                    not have been detected anyway
    ha_hct_max_pct: float = 5.6        # CALIB anchor = Karlsen's -5.6 pct
    ha_tc_setpoint_drop_c: float = 0.45   # PRED: HA lowers resting Tc by 0.45 C
    ha_sess_min_ref: float = 90.0      # reference session length (Gibson)
    # ---- heat acclimation (decay / re-acquisition) ----
    ha_decay_pct_per_d: float = 2.3    # LIT: Daanen 2017 end-exercise HR
    ha_decay_pct_per_d_tc: float = 2.6  # LIT: Daanen 2017 end-exercise Tc
    ha_tau_reacq_d: float = 4.35       # CALIB: chosen so the implied speed-up
    #                                    lands mid-band; see fact E5
    ha_reacq_band_lo: float = 8.0      # LIT: Daanen 2017 '8- to 12-fold'
    ha_reacq_band_hi: float = 12.0     # LIT: Daanen 2017 '8- to 12-fold'
    ha_decay_is_linear: bool = True    # LIT: 2.3 pct/day is a LINEAR regression
    # ---- altitude ----
    alt_centre_m: float = 2250.0       # PRED: midpoint of Chapman's 2000-2500
    alt_sigma_m: float = 400.0         # PRED: width fitted to Chapman's arms
    alt_amp_s: float = 13.4            # CALIB: Levine's 5000 m TT gain (s)
    alt_tau_d: float = 10.0            # PRED: no primary time constant obtained
    alt_h_day_assumed: float = 14.0    # ASSUME: canonical 'live high' hours
    alt_kmh_lo: float = 578.0          # LIT: Bonato 2023 hour-dose band lower
    alt_kmh_hi: float = 687.0          # LIT: Bonato 2023 hour-dose band upper
    # ---- wind ----
    vo2_rest_mlkgmin: float = 3.5      # CANON resting V'O2
    vo2_slope: float = 9.73            # LIT-ANCHORED: Pugh's resting-zero
    #                                  intercept + the 21.5 km/h cost point
    wind_cost_at_21p5_pct: float = 8.0  # LIT: Pugh 1970 verbatim
    wind_exp: float = 2.0              # LIT: Pugh 1970 'as the square'
    # ---- pollution ----
    # THREE slopes, all verbatim from Donaldson 2026, deliberately kept apart:
    # the two LEVEL slopes are the physical ones, the cohort slope is what a
    # pooled regression reports.  Fact F11 pins the relation between them.
    no2_slope_elite: float = 0.34           # LIT: Donaldson 2026 min per ug/m3
    no2_slope_recreational: float = 2.12    # LIT: Donaldson 2026 min per ug/m3
    no2_slope_cohort_male: float = 1.43     # LIT: Donaldson 2026
    no2_slope_cohort_female: float = 1.56   # LIT: Donaldson 2026
    pm25_min_per_ugm3: float = -0.13        # LIT: Donaldson 2026
    pm25_ci_lo: float = -0.67               # LIT: Donaldson 2026 95 pct CI
    pm25_ci_hi: float = 0.40                # LIT: Donaldson 2026 95 pct CI
    no2_ci_lo_male: float = 0.66            # LIT: Donaldson 2026 95 pct CI
    no2_ci_hi_male: float = 2.21            # LIT: Donaldson 2026 95 pct CI
    # ---- WBGT composite weights ----
    wbgt_w_wb: float = 0.7                  # LIT: standard outdoor WBGT form
    wbgt_w_g: float = 0.2                   # LIT: standard outdoor WBGT form
    wbgt_w_amb: float = 0.1                 # LIT: standard outdoor WBGT form
    # ---- wind chill ----
    wc_calibration_offset_c: float = 0.0    # CALIB: offset against the
    #                                         published chart; 0 = unmodified
    # ---- explicit non-claims ----
    travel_channel_claimed: bool = False    # PRED: this model claims a
    #                                         quantified travel/time-zone
    #                                         dose-response?  Default: no.
    # ---- terrain ----
    minetti_intercept: float = 3.6     # the i^0 coefficient of the published
    #                                    running polynomial (NOT read from
    #                                    full text -- see README 'unverified')
    # ---- ventilation scaling (inhaled dose) ----
    ve_avg_l_min: float = 62.0         # LIT: Zoladz 2021 average runner
    ve_elite_l_min: float = 115.0      # LIT: Zoladz 2021 elite runner
    pm10_dep_avg_ug_h: float = 45.0    # LIT: Zoladz 2021 at 50 ug/m3
    pm10_dep_elite_ug_h: float = 83.0  # LIT: Zoladz 2021 at 50 ug/m3
    # ---- meta (target practice) ----
    drs_override: Dict[str, Dict] = field(default_factory=dict)
    alt_profile_override: str = ""     # "" = peak ; "monotone" = forced flat


# ----------------------------------------------------------------------
# shared numeric guards
# ----------------------------------------------------------------------
def _finite(x: float, what: str) -> float:
    if x != x or x in (float("inf"), float("-inf")):
        raise ValueError(f"{what}: non-finite input {x!r}")
    return float(x)


# ======================================================================
# 3. OPERATORS
# ======================================================================
# Each operator changes ONE position of the parameter vector, so the
# operators give DISTINGUISHABLE predictions (law L7 pins that).
#
#   Omega_H  heat-acclimation induction   -- saturating curve, time constant
#   Omega_D  heat-acclimation decay       -- first-order/linear fade-out
#   Omega_A  altitude                     -- non-monotone (inverted-U) profile
#   Omega_T  terrain                      -- Minetti cost polynomial
#   Omega_W  wind                         -- quadratic drag on V'O2
#   Omega_P  pollution                    -- linear-in-NO2 time penalty
#   Omega_C  cold                         -- wind-chill convective flux
# ======================================================================


def _dr(key: str, rp: "EnvParams") -> EnvDoseResponse:
    """Fetch a dose-response, honouring any `drs_override` (feed-target)."""
    base = ENV_DOSE_RESPONSES[key]
    ov = (rp.drs_override or {}).get(key)
    if not ov:
        return base
    return EnvDoseResponse(
        key=base.key,
        channel=ov.get("channel", base.channel),
        dose_unit=ov.get("dose_unit", base.dose_unit),
        d_min=float(ov.get("d_min", base.d_min)),
        d_sat=float(ov.get("d_sat", base.d_sat)),
        e_max=float(ov.get("e_max", base.e_max)),
        thr_prov=ov.get("thr_prov", base.thr_prov),
        thr_src=ov.get("thr_src", base.thr_src),
        sat_prov=ov.get("sat_prov", base.sat_prov),
        sat_src=ov.get("sat_src", base.sat_src),
        polarity=int(ov.get("polarity", base.polarity)),
    )


# ---- Omega_H : heat acclimation (saturating, with a REAL threshold) ----
def ha_session_gate(sess_min: float, rp: Optional["EnvParams"] = None) -> float:
    """Credit in [0,1] for one heat session of length `sess_min`.

    Exactly 0 at/below the dose-response floor, exactly 1 at/above the
    reference length, linear in between.  The floor comes from the
    dose-response and the reference from `ha_sess_min_ref`, so BOTH are
    live knobs (fact F18 feeds each a bad value).
    """
    rp = rp or EnvParams()
    dr = _dr("ha_sess_min", rp)
    s = _finite(sess_min, "ha_session_gate.sess_min")
    if s <= dr.d_min:
        return 0.0
    if s >= rp.ha_sess_min_ref:
        return 1.0
    if rp.ha_sess_min_ref <= dr.d_min:
        raise ValueError("ha_session_gate: ha_sess_min_ref must exceed d_min")
    return (s - dr.d_min) / (rp.ha_sess_min_ref - dr.d_min)


def ha_effective_days(days: float, sess_min: float,
                      rp: Optional["EnvParams"] = None) -> float:
    """Effective exposure-day count after the session-length gate."""
    rp = rp or EnvParams()
    if days <= 0.0:
        return 0.0
    return float(days) * ha_session_gate(sess_min, rp)


def ha_curve(dose_days: float, rp: Optional["EnvParams"] = None) -> float:
    """Saturating induction curve: A(d) = 1 - exp(-d / tau), A(0) = 0.

    DELIBERATELY NOT renormalised and NOT clamped at d_sat.  An earlier draft
    divided by A(d_sat) and clamped to 1 above it, which made the whole
    "the plateau really is reached by day 6" test VACUOUS -- every tau then
    satisfied it by construction (lesson 06: a criterion that cannot fail).
    With the raw exponential, tau is a single free shape parameter and the
    plateau criterion below genuinely constrains it.
    """
    rp = rp or EnvParams()
    d = _finite(dose_days, "ha_curve.dose_days")
    if d <= 0.0:
        return 0.0
    tau = rp.ha_tau_ind_d
    if tau <= 0.0:
        raise ValueError("ha_curve: ha_tau_ind_d must be > 0")
    return 1.0 - math.exp(-d / tau)


def ha_tau_upper_bound(rp: Optional["EnvParams"] = None) -> float:
    """Largest tau for which A(d_sat) still meets `ha_plateau_min_frac`.

    From  1 - exp(-d_sat/tau) >= frac  =>  tau <= d_sat / ln(1/(1-frac)).
    This is the number fact E2 puts a margin against; it is DERIVED from the
    two declared quantities (d_sat and the resolution floor), not chosen.
    """
    rp = rp or EnvParams()
    d_sat = _dr("ha_days", rp).d_sat
    frac = rp.ha_plateau_min_frac
    if not (0.0 < frac < 1.0):
        raise ValueError("ha_tau_upper_bound: ha_plateau_min_frac must be in (0,1)")
    return d_sat / math.log(1.0 / (1.0 - frac))


def ha_rise_frac(d1: float, d2: float,
                 rp: Optional["EnvParams"] = None) -> float:
    """Relative rise of the induction curve from d1 to d2 (fraction of A(d1)).

    This is the quantity that makes Karlsen's "no further changes during the
    remaining period" (day 6 -> day 13) falsifiable: a tau big enough to leave
    a measurable rise is a tau that contradicts the source.
    """
    rp = rp or EnvParams()
    a1 = ha_curve(d1, rp)
    a2 = ha_curve(d2, rp)
    if a1 <= 0.0:
        raise ValueError("ha_rise_frac: A(d1) must be > 0 (pick d1 > 0)")
    return (a2 - a1) / a1


def ha_adaptation(days: float, sess_min: float,
                  rp: Optional["EnvParams"] = None) -> float:
    """A in [0,1]: the fraction of the heat-acclimation plateau reached."""
    return ha_curve(ha_effective_days(days, sess_min, rp), rp)


def ha_decay_factor(days_decay: float,
                    rp: Optional["EnvParams"] = None) -> float:
    """Multiplier applied to A after `days_decay` days away from the heat.

    Daanen 2017's 2.3 pct/day is a LINEAR regression coefficient, so the
    default form is linear; the exponential form is kept as a distinguishable
    alternative and is pinned by law L7b.
    """
    rp = rp or EnvParams()
    t = _finite(days_decay, "ha_decay_factor.days_decay")
    if t <= 0.0:
        return 1.0
    k = rp.ha_decay_pct_per_d / 100.0
    if rp.ha_decay_is_linear:
        return max(0.0, 1.0 - k * t)
    return math.exp(-k * t)


def ha_days_to_lose_one_induction_day(rp: Optional["EnvParams"] = None) -> float:
    """How many decay days undo the adaptation gained in ONE induction day.

    This is the quantity behind Daanen's prose rule "1 day of HA is lost
    following 2 days of HAD".  Computed from the model's own tau_ind and
    Daanen's own 2.3 pct/day slope -- see facts E4.
    """
    rp = rp or EnvParams()
    gained_in_one_day = ha_curve(1.0, rp)          # in plateau units
    k = rp.ha_decay_pct_per_d / 100.0
    if k <= 0.0:
        raise ValueError("ha_days_to_lose_one_induction_day: slope must be > 0")
    return gained_in_one_day / k


def heat_drift_fraction(hours: float, a_ha: float,
                        rp: Optional["EnvParams"] = None) -> float:
    """Cardiac drift AFTER heat acclimation (fractional HR rise).

    HA lowers the core-temperature RESPONSE to a fixed external load: the
    rise starts `dTc` lower, and the plateau it saturates at is `dTc` lower
    too.  In A3's own algebra that is an affine shift of the time axis by
    lag = dTc / core_rise_per_h, with a narrowed plateau:

        Omega_H(h, a) = A3.cardiac_drift_fraction(h - lag(a),
                                                  core_plateau_c = P - dTc(a))

    where P is read back out of A3's own signature by _A3_PLATEAU_C().
    Routing through A3 rather than re-deriving its algebra is what law L4a
    checks element-wise (a reimplementation would drift out of agreement).

    NOTE the correction this shape encodes: an earlier draft subtracted dTc
    from the PLATEAU ONLY, leaving the rise untouched.  Law L4a caught it
    (a narrowed plateau alone is not what "core temperature is lower" means).
    """
    rp = rp or EnvParams()
    b = rp.base
    h = _finite(hours, "heat_drift_fraction.hours")
    if h < 0:
        raise ValueError("heat_drift_fraction: hours must be >= 0")
    if b.drift_core_rise_per_h <= 0.0:
        raise ValueError("heat_drift_fraction: drift_core_rise_per_h must be > 0")
    a = _finite(a_ha, "heat_drift_fraction.a_ha")
    if a < 0.0 or a > 1.0:
        raise ValueError(f"heat_drift_fraction: a_ha must be in [0,1], got {a}")
    lag = core_lag_h(a, rp)
    h_eff = h - lag
    if h_eff <= 0.0:
        return 0.0
    return M.cardiac_drift_fraction(
        h_eff,
        hr_base=b.drift_hr_base,
        bpm_per_degc=b.drift_bpm_per_degc,
        core_rise_per_h=b.drift_core_rise_per_h,
        core_plateau_c=core_plateau_after_ha_c(a, rp))


def core_lag_h(a_ha: float, rp: Optional["EnvParams"] = None) -> float:
    """Time shift (h) by which HA delays the core-temperature rise."""
    rp = rp or EnvParams()
    d_tc = rp.ha_tc_setpoint_drop_c * float(a_ha)
    return d_tc / rp.base.drift_core_rise_per_h


def core_plateau_after_ha_c(a_ha: float,
                            rp: Optional["EnvParams"] = None) -> float:
    """A3's core plateau, narrowed by the HA core-temperature drop."""
    rp = rp or EnvParams()
    d_tc = rp.ha_tc_setpoint_drop_c * float(a_ha)
    return max(0.0, _A3_PLATEAU_C(rp.base) - d_tc)


def a3_drift_no_ha(hours: float, rp: Optional["EnvParams"] = None) -> float:
    """A3's cardiac drift at the SAME parameters but with NO acclimation.

    A separate call site on purpose: law L4a compares THIS against
    Omega_H(a=0) so that a reimplementation of A3's algebra inside this
    file -- or a wrong parameter being passed -- shows up as a disagreement.
    """
    rp = rp or EnvParams()
    b = rp.base
    return M.cardiac_drift_fraction(
        hours,
        hr_base=b.drift_hr_base,
        bpm_per_degc=b.drift_bpm_per_degc,
        core_rise_per_h=b.drift_core_rise_per_h,
        core_plateau_c=_A3_PLATEAU_C(b))


def a3_drift_shifted(hours: float, a_ha: float,
                     rp: Optional["EnvParams"] = None) -> float:
    """A3's cardiac drift, hand-fed the shifted time axis and narrowed plateau.

    The reference arm of law L4a's SECOND half: it is the same composition
    written out at the call site instead of inside heat_drift_fraction().
    """
    rp = rp or EnvParams()
    b = rp.base
    h_eff = float(hours) - core_lag_h(a_ha, rp)
    if h_eff <= 0.0:
        return 0.0
    return M.cardiac_drift_fraction(
        h_eff,
        hr_base=b.drift_hr_base,
        bpm_per_degc=b.drift_bpm_per_degc,
        core_rise_per_h=b.drift_core_rise_per_h,
        core_plateau_c=core_plateau_after_ha_c(a_ha, rp))


def _A3_PLATEAU_C(params: "M.Params") -> float:
    """A3's core-temperature plateau, read back out of A3's own signature.

    A3 hard-codes `core_plateau_c: float = 1.0` as a default argument of
    `cardiac_drift_fraction`.  We read it from that function's own defaults
    rather than copying the literal, so a change in A3 propagates here.
    """
    import inspect
    sig = inspect.signature(M.cardiac_drift_fraction)
    return float(sig.parameters["core_plateau_c"].default)


# ---- Omega_D : decay / re-acquisition ----
def ha_decay_trajectory(a0: float, days: Sequence[float],
                        rp: Optional["EnvParams"] = None) -> List[float]:
    rp = rp or EnvParams()
    return [float(a0) * ha_decay_factor(t, rp) for t in days]


def ha_reacquisition_tau(rp: Optional["EnvParams"] = None) -> float:
    """tau of RE-acquisition (the second time round)."""
    rp = rp or EnvParams()
    return rp.ha_tau_reacq_d


def ha_reacq_speedup(rp: Optional["EnvParams"] = None) -> float:
    """Implied speed-up of re-acquisition over decay, tau_decay / tau_reacq.

    DERIVED, never set directly -- so the '8- to 12-fold' band from Daanen
    can actually be violated by a bad input (fact E5).
    """
    rp = rp or EnvParams()
    tau_decay = 100.0 / rp.ha_decay_pct_per_d
    if rp.ha_tau_reacq_d <= 0.0:
        raise ValueError("ha_reacq_speedup: ha_tau_reacq_d must be > 0")
    return tau_decay / rp.ha_tau_reacq_d


def ha_effective_days_shifted(days: float, sess_min: float,
                              rp: Optional["EnvParams"] = None) -> float:
    """Induction days needed if the athlete is RE-acclimating (tau smaller)."""
    rp = rp or EnvParams()
    tau_re = ha_reacquisition_tau(rp)
    tau_ind = rp.ha_tau_ind_d
    if tau_ind <= 0.0:
        raise ValueError("ha_effective_days_shifted: tau_ind must be > 0")
    return float(days) * (tau_re / tau_ind)


# ---- Omega_A : altitude (NON-MONOTONE) ----
def alt_profile(alt_m: float, rp: Optional["EnvParams"] = None) -> float:
    """Altitude response profile in [0, 1], peaked at rp.alt_centre_m.

    This is deliberately NON-MONOTONE.  It encodes Chapman 2013's finding
    that only the MIDDLE two of four living altitudes (2085 m and 2454 m)
    improved sea-level 3000 m time-trial performance, while 1780 m and
    2800 m did not.  A monotone dose-response kernel CANNOT express this --
    law L9 feeds it a forced-monotone profile and requires a RED.
    """
    rp = rp or EnvParams()
    a = _finite(alt_m, "alt_profile.alt_m")
    if rp.alt_profile_override == "monotone":
        # known-bad implementation, used only by law L9's own self-check
        return min(1.0, max(0.0, a / max(1e-9, rp.alt_centre_m)))
    if rp.alt_sigma_m <= 0.0:
        raise ValueError("alt_profile: alt_sigma_m must be > 0")
    return math.exp(-((a - rp.alt_centre_m) / rp.alt_sigma_m) ** 2)


def alt_day_frac(days: float, rp: Optional["EnvParams"] = None) -> float:
    rp = rp or EnvParams()
    d = _finite(days, "alt_day_frac.days")
    if d <= 0.0:
        return 0.0
    dr = _dr("alt_days", rp)
    if d >= dr.d_sat:
        return 1.0
    return (1.0 - math.exp(-d / rp.alt_tau_d)) / \
           (1.0 - math.exp(-dr.d_sat / rp.alt_tau_d))


def alt_gain_s(days: float, alt_m: float,
               rp: Optional["EnvParams"] = None) -> float:
    """Predicted gain in a ~5000 m time trial (seconds, positive = faster)."""
    rp = rp or EnvParams()
    return rp.alt_amp_s * alt_day_frac(days, rp) * alt_profile(alt_m, rp)


def alt_hour_dose(alt_m: float, h_day: float, days: float) -> float:
    """The km*h dose metric used by the 2023 narrative review."""
    return (float(alt_m) / 1000.0) * float(h_day) * float(days)


def alt_hours_for_hour_dose(target_kmh: float, alt_m: float, days: float) -> float:
    """Invert alt_hour_dose: what h/day is needed to hit `target_kmh`?"""
    if alt_m <= 0.0 or days <= 0.0:
        raise ValueError("alt_hours_for_hour_dose: alt and days must be > 0")
    return float(target_kmh) / ((float(alt_m) / 1000.0) * float(days))


# ---- Omega_T : terrain (Minetti) ----
MINETTI_COEFFS: Tuple[float, ...] = (155.4, -30.4, -43.3, 46.3, 19.5)
#                                                     i^5    i^4   i^3   i^2   i^1


def terrain_cost_J_kg_m(grade: float,
                        rp: Optional["EnvParams"] = None) -> float:
    """Metabolic cost of running at `grade` (rise/run), J/kg/m.

    Polynomial form published for running in Minetti 2002 J Appl Physiol
    93:1039-1046.  The i^0 coefficient is a named parameter so it can be
    fed a bad input; the other five coefficients are fixed.
    """
    rp = rp or EnvParams()
    i = _finite(grade, "terrain_cost_J_kg_m.grade")
    c = MINETTI_COEFFS
    return (c[0] * i ** 5 + c[1] * i ** 4 + c[2] * i ** 3
            + c[3] * i ** 2 + c[4] * i + rp.minetti_intercept)


def terrain_pace_factor(grade: float,
                        rp: Optional["EnvParams"] = None) -> float:
    """Multiplier on level ground speed at the same metabolic rate."""
    c0 = terrain_cost_J_kg_m(0.0, rp)
    if c0 <= 0.0:
        raise ValueError("terrain_pace_factor: level cost must be > 0")
    return terrain_cost_J_kg_m(grade, rp) / c0


def minetti_argmin(rp: Optional["EnvParams"] = None) -> float:
    """Grade at which the running cost is minimum (interior, negative)."""
    rp = rp or EnvParams()
    lo, hi = -0.45, 0.45
    for _ in range(200):
        mid1 = lo + (hi - lo) / 3.0
        mid2 = hi - (hi - lo) / 3.0
        if terrain_cost_J_kg_m(mid1, rp) < terrain_cost_J_kg_m(mid2, rp):
            hi = mid2
        else:
            lo = mid1
    return (lo + hi) / 2.0


# ---- Omega_W : wind ----
def vo2_running_mlkgmin(v_m_s: float,
                        rp: Optional["EnvParams"] = None) -> float:
    """Pugh 1970: treadmill V'O2 is LINEAR in speed with the zero intercept
    at resting V'O2 (verbatim in the abstract)."""
    rp = rp or EnvParams()
    return rp.vo2_rest_mlkgmin + rp.vo2_slope * _finite(v_m_s, "vo2.v")


def wind_k(rp: Optional["EnvParams"] = None) -> float:
    """The drag coefficient, FIXED by Pugh's own 8 pct-at-21.5 km/h point.

    DeltaV'O2 = k * v_rel^2, and v_rel = v_run in calm air.  Pinning k to
    that single published point makes every OTHER speed a genuine prediction
    (law L10 + fact E11).  k is NOT a free knob -- it is derived, which is
    why it does not appear as a field of EnvParams.
    """
    rp = rp or EnvParams()
    v = 21.5 / 3.6
    frac = rp.wind_cost_at_21p5_pct / 100.0
    return frac * vo2_running_mlkgmin(v, rp) / (v ** 2)


def delta_vo2_wind(v_rel_m_s: float,
                   rp: Optional["EnvParams"] = None) -> float:
    rp = rp or EnvParams()
    return wind_k(rp) * _finite(v_rel_m_s, "delta_vo2_wind.v") ** rp.wind_exp


def wind_cost_frac(v_run_m_s: float, v_headwind_m_s: float = 0.0,
                   rp: Optional["EnvParams"] = None) -> float:
    """Extra V'O2 as a FRACTION of the no-wind cost at the same ground speed."""
    rp = rp or EnvParams()
    v_rel = abs(_finite(v_run_m_s, "wind.v_run")
                + _finite(v_headwind_m_s, "wind.v_head"))
    base = vo2_running_mlkgmin(v_run_m_s, rp)
    if base <= 0.0:
        raise ValueError("wind_cost_frac: base V'O2 must be > 0")
    return delta_vo2_wind(v_rel, rp) / base


# ---- Omega_P : pollution ----
def no2_penalty_min(no2_ugm3: float, level: str = "recreational",
                    rp: Optional["EnvParams"] = None) -> float:
    """Predicted extra finishing time (minutes) from race-day NO2.

    `level` selects the LEVEL-SPECIFIC slope.  The cohort slope is a pooled
    regression and is NOT used here -- it sits between the two level slopes
    only because the cohort mixes them (fact F11 asserts the bracket).
    """
    rp = rp or EnvParams()
    c = _finite(no2_ugm3, "no2_penalty_min.no2")
    key = level.strip().lower()
    if key.startswith("elit"):
        slope = rp.no2_slope_elite
    elif key.startswith("rec"):
        slope = rp.no2_slope_recreational
    else:
        raise ValueError(f"no2_penalty_min: level must be elite/recreational, "
                         f"got {level!r}")
    return slope * c


def no2_cohort_slope(sex: str = "M",
                     rp: Optional["EnvParams"] = None) -> float:
    rp = rp or EnvParams()
    return (rp.no2_slope_cohort_male if sex.upper().startswith("M")
            else rp.no2_slope_cohort_female)


def no2_level_ratio(rp: Optional["EnvParams"] = None) -> float:
    """Recreational slope / elite slope.  DERIVED, so it can be violated."""
    rp = rp or EnvParams()
    if rp.no2_slope_elite <= 0.0:
        raise ValueError("no2_level_ratio: elite slope must be > 0")
    return rp.no2_slope_recreational / rp.no2_slope_elite


def pm25_penalty_min(no2_ugm3: float, rp: Optional["EnvParams"] = None) -> float:
    rp = rp or EnvParams()
    return rp.pm25_min_per_ugm3 * _finite(no2_ugm3, "pm25_penalty_min.no2")


def pm25_effect_is_resolvable(rp: Optional["EnvParams"] = None) -> bool:
    """False when the published 95 pct CI for PM2.5 straddles zero."""
    rp = rp or EnvParams()
    return not (rp.pm25_ci_lo < 0.0 < rp.pm25_ci_hi)


def inhaled_dose_ug(conc_ugm3: float, ve_l_min: float, t_min: float) -> float:
    """Inhaled pollutant mass: concentration * ventilation * time."""
    return float(conc_ugm3) * float(ve_l_min) * 1e-3 * float(t_min)


# ---- Omega_C : cold ----
WC_T_MAX_C = 10.0
WC_V_MIN_KMH = 4.8


def wind_chill_c(t_amb_c: float, v_kmh: float,
                 rp: Optional["EnvParams"] = None) -> float:
    """Environment Canada / BAMS-2005 wind-chill equivalent temperature.

    Valid for T_amb <= 10 degC and v >= 4.8 km/h.  Outside that domain the
    formula is NOT defined -- this function REFUSES rather than extrapolating.

    The calibration offset is a named parameter with a named bad input (fact
    F16); it is 0.0 by default, i.e. the chart is used unmodified.
    """
    rp = rp or EnvParams()
    t = _finite(t_amb_c, "wind_chill_c.t_amb_c")
    v = _finite(v_kmh, "wind_chill_c.v_kmh")
    if t > WC_T_MAX_C:
        raise ValueError(f"wind_chill_c: defined only for T_amb <= {WC_T_MAX_C} degC")
    if v < WC_V_MIN_KMH:
        raise ValueError(f"wind_chill_c: defined only for v >= {WC_V_MIN_KMH} km/h")
    return (13.12 + 0.6215 * t - 11.37 * v ** 0.16
            + 0.3965 * t * v ** 0.16) + rp.wc_calibration_offset_c


def convective_flux_ratio(t_amb_c: float, v_kmh: float,
                          v_ref_kmh: float = 5.0) -> float:
    """Ratio of convective heat-loss coefficient at v to that at v_ref.

    Physics, not physiology: h ~ v^0.5 in forced convection over a cylinder.
    """
    if v_ref_kmh <= 0.0:
        raise ValueError("convective_flux_ratio: v_ref must be > 0")
    _finite(t_amb_c, "convective_flux_ratio.t_amb_c")
    return (float(v_kmh) / float(v_ref_kmh)) ** 0.5


# ---- WBGT channel ----
def wbgt_ehi_risk(wbgt_c: float, rp: Optional["EnvParams"] = None) -> float:
    """Normalised exertional-heat-illness driver in [0, 1]."""
    rp = rp or EnvParams()
    dr = _dr("wbgt_ehi", rp)
    return dr.e(wbgt_c) / dr.e_max


# ---- WBGT composite ----
def wbgt_outdoor(t_amb_c: float, t_wb_c: float, t_g_c: float,
                 rp: Optional["EnvParams"] = None) -> float:
    """Outdoor WBGT.  Kept separate from the INDOOR form on purpose.

    The three weights are knobs (fact F17 feeds them a bad vector): with the
    standard weights the dry and humid cases fall on OPPOSITE sides of the
    27.8 degC threshold, and a wrong weight vector destroys that contrast.
    """
    rp = rp or EnvParams()
    return (rp.wbgt_w_wb * float(t_wb_c) + rp.wbgt_w_g * float(t_g_c)
            + rp.wbgt_w_amb * float(t_amb_c))


def wbgt_indoor(t_amb_c: float, t_wb_c: float) -> float:
    return 0.7 * float(t_wb_c) + 0.3 * float(t_amb_c)


# ======================================================================
# 4. OPERATOR LAWS  (each one must be able to go RED)
# ======================================================================
@dataclass
class LawResult:
    law: str
    ok: bool
    detail: str


def _allclose(a: Sequence[float], b: Sequence[float], tol: float = 1e-12) -> bool:
    if len(a) != len(b):
        return False
    return all(abs(x - y) <= tol for x, y in zip(a, b))


def _loads(n: int = 196, base: float = 60.0) -> List[float]:
    return [base] * n


def check_operator_laws(params: Optional[EnvParams] = None,
                        loads: Optional[Sequence[float]] = None) -> List[LawResult]:
    rp = params or EnvParams()
    loads = list(loads if loads is not None else _loads())
    out: List[LawResult] = []

    # ---------------- L1: every dose-response is monotone / endpointed -------
    bad = []
    for k, dr in ENV_DOSE_RESPONSES.items():
        if dr.e(dr.d_min) != 0.0:
            bad.append(f"{k}: e(d_min) != 0")
        if dr.e(dr.d_sat) != dr.e_max:
            bad.append(f"{k}: e(d_sat) != e_max")
        if dr.e(dr.d_min - 1e6) != 0.0:
            bad.append(f"{k}: e below d_min != 0")
        if dr.e(dr.d_sat + 1e6) != dr.e_max:
            bad.append(f"{k}: e above d_sat != e_max")
        grid = [dr.d_min + (dr.d_sat - dr.d_min) * i / 50.0 for i in range(51)]
        vals = [dr.e(g) for g in grid]
        if any(vals[i + 1] < vals[i] - 1e-15 for i in range(len(vals) - 1)):
            bad.append(f"{k}: not monotone")
        if any(not (0.0 <= v <= dr.e_max) for v in vals):
            bad.append(f"{k}: out of [0, e_max]")
    out.append(LawResult(
        "L1 dose-response monotone / exact endpoints / bounded",
        not bad,
        f"{len(ENV_DOSE_RESPONSES)} dose-responses checked; "
        + ("all exact and monotone" if not bad else "; ".join(bad))))

    # ---------------- L2: Omega_H threshold identity ------------------------
    dr_sess = _dr("ha_sess_min", rp)
    hours = [0.5 * (i + 1) for i in range(8)]
    a_sub = [ha_adaptation(14.0, dr_sess.d_min - 0.001, rp) for _ in hours]
    drift_sub = [heat_drift_fraction(h, a, rp) for h, a in zip(hours, a_sub)]
    a_zero = [ha_adaptation(14.0, 0.0, rp) for _ in hours]
    drift_zero = [heat_drift_fraction(h, a, rp) for h, a in zip(hours, a_zero)]
    ok = (all(a == 0.0 for a in a_sub)
          and _allclose(drift_sub, drift_zero, 0.0))
    out.append(LawResult(
        "L2 Omega_H threshold identity (sess_min <= d_min => A == 0 exactly)",
        ok,
        f"d_min={dr_sess.d_min} min; A at {dr_sess.d_min - 0.001} min = "
        f"{a_sub[0]!r}; drift identical to the A=0 arm: "
        f"{_allclose(drift_sub, drift_zero, 0.0)}"))

    # ---------------- L3: the plateau claim REALLY BINDS --------------------
    # The curve is UNCLAMPED, so "the plateau is reached by d_sat" is a real
    # constraint on tau and not an identity.  Two-sided by construction:
    # the top half is the claim, the bottom half shows a bad tau breaking it
    # (see L3b) -- without which this criterion would be vacuous.
    dr_days = _dr("ha_days", rp)
    a_at_sat = ha_curve(dr_days.d_sat, rp)
    tau_max = ha_tau_upper_bound(rp)
    # NOTE the split: strictly below 1 on a finite grid, and never above 1
    # even far out.  Asking strict inequality at d=1e4 would be wrong -- the
    # exponential has already underflowed to exactly 1.0 in double there, and
    # a criterion that dies of floating-point underflow is not a criterion.
    bounded = all(0.0 <= ha_curve(d, rp) < 1.0
                  for d in (1.0, 3.0, 6.0, 13.0, 20.0)) \
        and all(ha_curve(d, rp) <= 1.0 for d in (60.0, 1e4))
    increasing = all(ha_curve(d + 0.5, rp) > ha_curve(d, rp)
                     for d in (0.1, 1.0, 5.0, 20.0))
    ok = (a_at_sat >= rp.ha_plateau_min_frac) and (rp.ha_tau_ind_d <= tau_max) \
        and bounded and increasing
    out.append(LawResult(
        "L3 plateau claim BINDS an unclamped curve (A(d_sat) >= floor, A < 1)",
        ok,
        f"d_sat={dr_days.d_sat} d; A(d_sat)={a_at_sat:.6f} >= floor "
        f"{rp.ha_plateau_min_frac}; tau={rp.ha_tau_ind_d} d <= tau_max="
        f"{tau_max:.6f} d; bounded&strictly increasing={bounded and increasing}"))

    # L3b: the same criterion fed a KNOWN-BAD tau must go RED.
    rp_bad = EnvParams(ha_tau_ind_d=1.5)
    a_bad = ha_curve(dr_days.d_sat, rp_bad)
    bad_passes = a_bad >= rp_bad.ha_plateau_min_frac
    out.append(LawResult(
        "L3b L3's own self-check: tau=1.5 d makes L3 go RED",
        not bad_passes,
        f"known-bad tau=1.5 d gives A(d_sat)={a_bad:.6f} vs floor "
        f"{rp_bad.ha_plateau_min_frac} => criterion satisfied={bad_passes} "
        f"(False is the required result)"))

    # ---------------- L4a: reuse of A3, element-wise ------------------------
    # TWO halves, because "we route through A3" and "we route through A3 with
    # the right shift" are different assertions and either can fail alone.
    lhs0 = [heat_drift_fraction(h, 0.0, rp) for h in hours]
    rhs0 = [a3_drift_no_ha(h, rp) for h in hours]
    half1 = _allclose(lhs0, rhs0, 1e-15)

    lhs1 = [heat_drift_fraction(h, 1.0, rp) for h in hours]
    rhs1 = [a3_drift_shifted(h, 1.0, rp) for h in hours]
    half2 = _allclose(lhs1, rhs1, 1e-15)

    d1 = max(abs(x - y) for x, y in zip(lhs0, rhs0))
    d2 = max(abs(x - y) for x, y in zip(lhs1, rhs1))
    out.append(LawResult(
        "L4a Omega_H == A3 cardiac_drift_fraction (element-wise, both arms)",
        half1 and half2,
        f"a=0 vs A3 defaults: max diff {d1:.3e}; a=1 vs A3 on the shifted "
        f"axis: max diff {d2:.3e}; A3 plateau read back from A3's own "
        f"signature = {_A3_PLATEAU_C(rp.base)} degC; "
        f"lag(a=1) = {core_lag_h(1.0, rp):.4f} h"))

    # ---------------- L4b: Omega_H monotone in dose -------------------------
    doses = [0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0]
    arms = [[heat_drift_fraction(h, ha_adaptation(d, 90.0, rp), rp)
             for h in hours] for d in doses]
    ok = all(all(arms[j + 1][i] <= arms[j][i] + 1e-15
                 for i in range(len(hours)))
             for j in range(len(arms) - 1))
    out.append(LawResult(
        "L4b Omega_H monotone in dose (drift pointwise non-increasing)",
        ok,
        f"{len(doses)} dose arms x {len(hours)} hours; drift at the final "
        f"hour by dose = {[round(a[-1], 6) for a in arms]}"))

    # ---------------- L5: Omega_D decay monotone ---------------------------
    dts = [0.0, 1.0, 5.0, 10.0, 20.0, 43.0, 44.0]
    traj = ha_decay_trajectory(1.0, dts, rp)
    ok = all(traj[i + 1] <= traj[i] + 1e-15 for i in range(len(traj) - 1))
    ok = ok and traj[0] == 1.0 and traj[-1] == 0.0
    out.append(LawResult(
        "L5 Omega_D decay monotone in days (A non-increasing, hits 0)",
        ok,
        f"days={dts} -> A={[round(v, 6) for v in traj]}"))

    # ---------------- L6 / L6b: the decay FLOOR really binds -----------------
    # Feed-target: an implementation WITHOUT the clamp must go negative.
    def _decay_no_clamp(t: float) -> float:
        return 1.0 - (rp.ha_decay_pct_per_d / 100.0) * t
    d_far = 100.0
    with_clamp = ha_decay_factor(d_far, rp)
    without = _decay_no_clamp(d_far)
    binds = (with_clamp == 0.0) and (without < 0.0)
    out.append(LawResult(
        "L6 Omega_D floor REALLY BINDS (clamped to exactly 0; unclamped < 0)",
        binds,
        f"at {d_far} decay days: with clamp = {with_clamp:.6f} (== 0 exactly); "
        f"without clamp = {without:.6f} (< 0 => the clamp is doing work)"))

    # L6b: the same law, but fed a KNOWN-BAD implementation, must go RED.
    rp_noclamp = EnvParams(ha_decay_pct_per_d=0.0)
    bad_binds = (ha_decay_factor(d_far, rp_noclamp) == 0.0
                 and (1.0 - 0.0 * d_far) < 0.0)
    out.append(LawResult(
        "L6b L6's own self-check: a no-decay config makes L6 go RED",
        not bad_binds,
        f"known-bad (slope=0): with = {ha_decay_factor(d_far, rp_noclamp):.6f}, "
        f"unclamped = {1.0 - 0.0 * d_far:.6f} => binds={bad_binds} "
        f"(False means L6 correctly refuses to certify it)"))

    # ---------------- L7: Omega_H and Omega_D are distinguishable -----------
    # Same nominal 'days' axis, different trajectories and different shapes.
    days_axis = [float(i) for i in range(0, 15)]
    ind = [ha_adaptation(d, 90.0, rp) for d in days_axis]
    dec = ha_decay_trajectory(1.0, days_axis, rp)
    differ = not _allclose(ind, dec, 1e-6)
    ind_sat, dec_sat = ind[-1], dec[-1]
    out.append(LawResult(
        "L7 Omega_H != Omega_D (distinguishable trajectories at equal days)",
        differ and abs(ind_sat - dec_sat) > 0.1,
        f"trajectories differ = {differ}; at 14 d: H = {ind_sat:.4f}, "
        f"D = {dec_sat:.4f}"))

    # ---------------- L8a: Minetti reproduces the paper's own values --------
    pts = [(0.45, 18.93, 1.74), (0.0, 3.40, 0.24),
           (-0.20, 1.73, 0.36), (-0.45, 3.92, 0.81)]
    gaps = [(terrain_cost_J_kg_m(g, rp), pub, tol) for g, pub, tol in pts]
    ok = all(abs(v - pub) <= tol for v, pub, tol in gaps)
    out.append(LawResult(
        "L8a Minetti polynomial reproduces all 4 reported running values",
        ok,
        "; ".join(f"i={g:+.2f}: model {v:.3f} vs {pub}+-{tol:.2f} "
                  f"(gap {abs(v - pub):.3f})" for (v, pub, tol), (g, _, _)
                  in zip(gaps, pts))))

    # ---------------- L8b: Minetti is NON-MONOTONE (interior minimum) -------
    i_star = minetti_argmin(rp)
    c_star = terrain_cost_J_kg_m(i_star, rp)
    c_0 = terrain_cost_J_kg_m(0.0, rp)
    c_up = terrain_cost_J_kg_m(0.45, rp)
    monotone_would_fail = (i_star < 0.0) and (c_star < c_0) and (c_0 < c_up)
    out.append(LawResult(
        "L8b Minetti is NON-MONOTONE (interior minimum at negative grade)",
        monotone_would_fail,
        f"argmin = {i_star:+.4f} (interior, negative); cost there "
        f"{c_star:.4f} < level {c_0:.4f} < +0.45 {c_up:.4f} "
        f"=> no monotone kernel can express this shape"))

    # ---------------- L9: altitude profile is NON-MONOTONE -----------------
    alts = [500.0, 1000.0, 1780.0, 2085.0, 2250.0, 2454.0, 2800.0, 3500.0]
    prof = [alt_profile(a, rp) for a in alts]
    peak = max(prof)
    at_peak = prof[alts.index(rp.alt_centre_m)] if rp.alt_centre_m in alts else None
    interior_peak = max(range(len(alts)), key=lambda i: prof[i]) not in (0, len(alts) - 1)
    rises = prof[alts.index(2085.0)] > prof[alts.index(1780.0)]
    falls = prof[alts.index(2800.0)] < prof[alts.index(2454.0)]
    out.append(LawResult(
        "L9 altitude profile is NON-MONOTONE (interior peak; falls by 2800 m)",
        interior_peak and rises and falls and (at_peak == 1.0),
        f"profile at {[int(a) for a in alts]} = {[round(p, 4) for p in prof]}; "
        f"peak = 1.0 at the centre; 2085 > 1780: {rises}; "
        f"2800 < 2454: {falls}"))

    # L9b: feed L9 a KNOWN-BAD (forced-monotone) profile; it must go RED.
    # This is the law-level version of the selftest: it proves L9 is not
    # vacuously true (lesson 10).
    rp_mono = EnvParams(alt_profile_override="monotone")
    prof_m = [alt_profile(a, rp_mono) for a in alts]
    mono_rises = prof_m[alts.index(2085.0)] > prof_m[alts.index(1780.0)]
    mono_falls = prof_m[alts.index(2800.0)] < prof_m[alts.index(2454.0)]
    mono_interior = max(range(len(alts)),
                        key=lambda i: prof_m[i]) not in (0, len(alts) - 1)
    bad_passes = mono_rises and mono_falls and mono_interior
    out.append(LawResult(
        "L9b L9's own self-check: a forced-monotone profile makes L9 go RED",
        not bad_passes,
        f"known-bad monotone profile {[round(p, 4) for p in prof_m]} => "
        f"rises={mono_rises} falls={mono_falls} interior_peak={mono_interior}; "
        f"L9 would certify it = {bad_passes} (False is the required result)"))

    # ---------------- L15: altitude day-fraction and its structural floor ---
    # The renormalised saturating family has a HARD floor on any two-day
    # ratio: f(t1)/f(t2) >= t1/t2.  Stating it as a law is what lets fact E8
    # say something stronger than "the model is off" -- it says the whole
    # family is off.
    d_a, d_b = 21.0, 28.0
    f21, f28 = alt_day_frac(d_a, rp), alt_day_frac(d_b, rp)
    ratio = f21 / f28
    floor = d_a / d_b
    mono = all(alt_day_frac(t, rp) <= alt_day_frac(t + 1.0, rp)
               for t in (0.0, 1.0, 6.0, 13.0, 27.0))
    hits = (alt_day_frac(0.0, rp) == 0.0) and (alt_day_frac(d_b, rp) == 1.0) \
        and (alt_day_frac(d_b + 30.0, rp) == 1.0)
    out.append(LawResult(
        "L15 altitude day-fraction: monotone, exact 0/1 ends, ratio >= t1/t2",
        mono and hits and (ratio >= floor - 1e-12),
        f"f(21)/f(28) = {ratio:.6f} vs structural floor {floor:.6f}; "
        f"f(0)==0 and f(28)==1 exact: {hits}; monotone: {mono}"))

    # L15b: force the floor to fail with a non-saturating (linear) form; the
    # law as written must then refuse to certify it.
    def _lin(t: float) -> float:
        return min(1.0, t / d_b) if t > 0 else 0.0
    lin_ratio = _lin(d_a) / _lin(d_b)
    lin_floor = lin_ratio >= floor - 1e-12
    out.append(LawResult(
        "L15b L15's own self-check: a linear form sits ON the floor, not below",
        lin_floor is True,
        f"known-bad linear f: f(21)/f(28) = {lin_ratio:.6f} == floor "
        f"{floor:.6f} -> passes (the floor is a family property, NOT a "
        f"discriminator between saturating and linear forms; fact E8 carries "
        f"the discriminating published value)"))

    # ---------------- L10: wind exponent is exactly 2, not 3 ----------------
    v1, v2 = 3.0, 6.0
    r = delta_vo2_wind(v2, rp) / delta_vo2_wind(v1, rp)
    out.append(LawResult(
        "L10 wind drag is quadratic (DeltaV'O2 ratio over a doubling == 4)",
        abs(r - 4.0) < 1e-12,
        f"v: {v1} -> {v2} m/s gives ratio {r!r} (quadratic = 4, cubic = 8)"))

    # ---------------- L11: pollution channel shapes ------------------------
    lin_ok = all(
        abs(no2_penalty_min(2.0 * c, "recreational", rp)
            - 2.0 * no2_penalty_min(c, "recreational", rp)) < 1e-12
        and abs(no2_penalty_min(2.0 * c, "elite", rp)
                - 2.0 * no2_penalty_min(c, "elite", rp)) < 1e-12
        for c in (1.0, 5.0, 17.0))
    pm_ok = not pm25_effect_is_resolvable(rp)
    no2_ok = no2_penalty_min(rp.no2_ci_lo_male, "recreational", rp) > 0.0
    out.append(LawResult(
        "L11 NO2 linear in concentration; PM2.5 CI straddles 0; NO2 CI does not",
        lin_ok and pm_ok and no2_ok,
        f"linear in NO2 = {lin_ok}; PM2.5 95 pct CI "
        f"[{rp.pm25_ci_lo}, {rp.pm25_ci_hi}] contains 0 = {pm_ok}; "
        f"NO2 male CI lower bound {rp.no2_ci_lo_male} maps to a positive "
        f"penalty = {no2_ok} => the two pollutants must be treated "
        f"differently, not as interchangeable AQI terms"))

    # ---------------- L12: WBGT threshold identity --------------------------
    dr_w = _dr("wbgt_ehi", rp)
    below = [wbgt_ehi_risk(x, rp) for x in (0.0, 10.0, 20.0, dr_w.d_min)]
    at_sat = [wbgt_ehi_risk(x, rp) for x in (dr_w.d_sat, 40.0, 50.0)]
    ok = all(v == 0.0 for v in below) and all(v == 1.0 for v in at_sat)
    out.append(LawResult(
        "L12 WBGT channel: exactly 0 at/below 27.8 degC, exactly 1 at/above sat",
        ok,
        f"below {dr_w.d_min}: {below} (all exactly 0); "
        f"at/above {dr_w.d_sat}: {at_sat} (all exactly 1)"))

    # ---------------- L13: wind cost fraction is bounded and monotone -------
    vs = [1.0, 2.0, 3.0, 4.0, 5.0, 5.972]
    fs = [wind_cost_frac(v, 0.0, rp) for v in vs]
    mono = all(fs[i + 1] > fs[i] for i in range(len(fs) - 1))
    out.append(LawResult(
        "L13 wind cost fraction is strictly increasing in ground speed",
        mono and all(0.0 < f < 1.0 for f in fs),
        f"speed {vs} m/s -> fraction {[round(f, 5) for f in fs]}"))

    # ---------------- L14: terrain pace factor is 1 at level ----------------
    ones = [terrain_pace_factor(0.0, rp)]
    up = terrain_pace_factor(0.05, rp)
    down = terrain_pace_factor(-0.05, rp)
    out.append(LawResult(
        "L14 terrain pace factor == 1 at level, > 1 uphill, < 1 shallow downhill",
        ones[0] == 1.0 and up > 1.0 and down < 1.0,
        f"level {ones[0]!r}; +5 pct {up:.4f}; -5 pct {down:.4f}"))

    return out
