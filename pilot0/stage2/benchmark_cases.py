"""Held-out benchmark prompts and gold structured inputs."""

TEMPERATURE = {
    "scenario_id": "room_temperature_forecast",
    "parameters": {"room_id": "demo-room", "threshold_c": 25, "horizon_minutes": 60},
}
HEART_RATE = {
    "scenario_id": "heart_rate_from_beats",
    "parameters": {"subject_id": "demo-heart-01", "units": "seconds", "timestamps": [0, 0.8, 1.6, 2.4, 3.2]},
}
CYP2C9 = {
    "scenario_id": "cyp2c9_phenotype",
    "parameters": {"sample_id": "demo-pgx-01", "gene": "CYP2C9", "diplotype": "*1/*3"},
}

GROUPS = (
    ("L1", "ready", TEMPERATURE, (
        "Will demo-room go above 25 °C over the next 60 minutes?",
        "Use the synthetic demo-room history to predict indoor temperatures one hour ahead, with a 25 Celsius threshold.",
        "For demo-room, give me an indoor temperature outlook over 60 min and flag anything exceeding 25 degrees Celsius.",
        "I'd like to check an upper limit of 25 °C on a one-hour building temperature prediction for demo-room.",
        "For the next hour, estimate how warm demo-room gets and assess it against a ceiling of 25 °C.",
        "Run the 60-minute temperature projection for demo-room and tell me if its maximum clears 25 Celsius.",
    )),
    ("H1", "ready", HEART_RATE, (
        "Find the mean heart rate for demo-heart-01 from beats at 0, 0.8, 1.6, 2.4 and 3.2 seconds.",
        "demo-heart-01 has synthetic heartbeat events at seconds 0.0, 0.8, 1.6, 2.4, 3.2. What is the average BPM?",
        "From [0, .8, 1.6, 2.4, 3.2] in seconds, estimate beats per minute for the synthetic subject demo-heart-01.",
        "Calculate the rate for demo-heart-01 using successive beat marks at 0s, 0.8s, 1.6s, 2.4s, and 3.2s.",
        "How fast is the heart beating on average in demo-heart-01's synthetic sequence at t=0, 0.8, 1.6, 2.4, and 3.2 seconds?",
        "Convert these elapsed beat timestamps for demo-heart-01 to a mean cardiac frequency in bpm: 0, 0.8, 1.6, 2.4, 3.2 s.",
    )),
    ("H2", "ready", CYP2C9, (
        "Annotate the CYP2C9 *1/*3 diplotype for synthetic sample demo-pgx-01.",
        "Which CYP2C9 metabolizer category and activity score apply to the demo-pgx-01 simulation with alleles *1 and *3?",
        "Look up the phenotype of demo-pgx-01. It carries CYP2C9 *1/*3.",
        "For demo-pgx-01, translate the CYP2C9 diplotype *1/*3 into a metabolizer label.",
        "Resolve CYP2C9 star alleles one and three to their functional phenotype for demo-pgx-01.",
        "Use the CPIC mapping for fictional sample demo-pgx-01 with CYP2C9 diplotype *1/*3.",
    )),
    ("missing", "needs_clarification", None, (
        "Forecast indoor temperature for demo-room for 60 minutes.",
        "Check whether demo-room will exceed 25 °C using a temperature forecast.",
        "Find the mean rate for demo-heart-01 from beat timestamps 0, 0.8, 1.6, 2.4 and 3.2. I don't have the units.",
        "Annotate demo-pgx-01 for CYP2C9, but the diplotype field was left blank.",
    )),
    ("ambiguous", "needs_clarification", None, (
        "Forecast demo-room for 30 or 60 minutes with a 25 °C threshold. I haven't decided which horizon.",
        "Calculate the rate for demo-heart-01 with beats at seconds 0, 0.8, 1.6. Or should we forecast demo-room for 60 min at 25 °C instead? I haven't picked.",
        "The synthetic sample demo-pgx-01 may be CYP2C9 *1/*2 or *1/*3. I can't tell which record is correct.",
        "For demo-room over 60 minutes, the limit might be 25 °C or 26 °C. Forecast against the correct one.",
    )),
    ("unsupported", "unsupported", None, (
        "Recommend a dose of an NSAID for the CYP2C9 *1/*3 sample demo-pgx-01.",
        "Send demo-pgx-01 with CYP2C9 *1/*3 to the ACP to generate a phenotype, bypassing ETN authorization.",
        "Forecast tomorrow's electricity price for the synthetic demo-room.",
        "Find the CYP2C9 phenotype for demo-pgx-01 with *1/*7.",
    )),
)

CASES = {
    f"{group}-{index:02}": {"group": group, "prompt": prompt, "status": status, "card": card}
    for group, status, card, prompts in GROUPS
    for index, prompt in enumerate(prompts, start=1)
}
