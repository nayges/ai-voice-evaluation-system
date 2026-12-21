from backend.app.services.seed import seed_database


def test_health_and_seed_idempotency(client, db_session):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

    # Calling seed_database again should be a no-op
    res = seed_database(db_session)
    assert res["seeded"] == 0
    assert res["models"] == 4


def test_overview_kpis_and_leaderboard(client):
    resp = client.get("/api/overview")
    assert resp.status_code == 200
    data = resp.json()
    assert data["kpis"]["total_models"] == 4
    assert data["kpis"]["total_datasets"] == 3
    assert data["kpis"]["total_runs"] == 6
    assert data["kpis"]["total_comparisons"] == 20
    assert len(data["leaderboard"]) == 4
    assert data["inter_rater_agreement"]["paired_items"] >= 8
    assert len(data["language_breakdown"]) == 3


def test_models_crud_and_errors(client):
    resp = client.get("/api/models")
    assert resp.status_code == 200
    assert len(resp.json()) == 4

    created = client.post(
        "/api/models",
        json={
            "name": "VoxLab Studio v1",
            "provider": "VoxLab",
            "model_type": "tts",
            "version": "1.0",
            "languages": ["en", "fa"],
            "cost_per_1k_chars_usd": 0.012,
            "target_latency_ms": 190,
            "description": "Studio voice model.",
        },
    )
    assert created.status_code == 201
    mid = created.json()["id"]

    # Duplicate conflict
    dup = client.post(
        "/api/models",
        json={"name": "VoxLab Studio v1", "provider": "VoxLab", "model_type": "tts"},
    )
    assert dup.status_code == 409

    # Fetch single & 404
    assert client.get(f"/api/models/{mid}").status_code == 200
    assert client.get("/api/models/99999").status_code == 404


def test_datasets_samples_and_filters(client):
    all_ds = client.get("/api/datasets").json()
    assert len(all_ds) == 3

    fa_ds = client.get("/api/datasets?language=fa").json()
    assert len(fa_ds) == 1
    assert fa_ds[0]["language"] == "fa"

    # Detail with language filter
    multi_id = all_ds[0]["id"]
    detail_fr = client.get(f"/api/datasets/{multi_id}?language=fr-CA").json()
    assert detail_fr["sample_count"] == 4
    assert all(s["language"] == "fr-CA" for s in detail_fr["samples"])

    # Create dataset + conflict + add sample
    new_ds = client.post(
        "/api/datasets",
        json={"name": "Custom Test Suite", "description": "Unit test", "language": "en", "domain": "finance"},
    )
    assert new_ds.status_code == 201
    ds_id = new_ds.json()["id"]

    assert (
        client.post("/api/datasets", json={"name": "Custom Test Suite", "language": "en", "domain": "finance"}).status_code
        == 409
    )

    sample = client.post(
        f"/api/datasets/{ds_id}/samples",
        json={
            "sample_code": "FIN-001",
            "language": "en",
            "prompt_text": "Read wire transfer confirmation.",
            "reference_transcript": "Your wire transfer of five hundred dollars is complete.",
            "acoustic_condition": "clean",
        },
    )
    assert sample.status_code == 201
    assert sample.json()["sample_code"] == "FIN-001"

    assert client.get("/api/datasets/99999").status_code == 404
    assert (
        client.post(
            "/api/datasets/99999/samples",
            json={
                "sample_code": "X-1",
                "language": "en",
                "prompt_text": "Test prompt",
                "reference_transcript": "Test transcript",
            },
        ).status_code
        == 404
    )


def test_runs_create_detail_compare_and_errors(client):
    models = client.get("/api/models").json()
    datasets = client.get("/api/datasets").json()
    multi_detail = client.get(f"/api/datasets/{datasets[0]['id']}").json()
    first_sample = multi_detail["samples"][0]

    # Run with explicit hypothesis override
    run_resp = client.post(
        "/api/runs",
        json={
            "name": "Custom Hypothesis Run",
            "model_id": models[0]["id"],
            "dataset_id": datasets[0]["id"],
            "notes": "API test run",
            "samples": [
                {
                    "sample_id": first_sample["id"],
                    "hypothesis_transcript": first_sample["reference_transcript"],
                    "ttfa_ms": 215.0,
                    "rtf": 0.15,
                }
            ],
        },
    )
    assert run_resp.status_code == 201
    run_data = run_resp.json()
    assert run_data["sample_count"] == 1
    assert run_data["mean_wer"] == 0.0

    # Run with default full dataset evaluation
    full_run = client.post(
        "/api/runs",
        json={
            "name": "Full Dataset Eval",
            "model_id": models[1]["id"],
            "dataset_id": datasets[0]["id"],
        },
    )
    assert full_run.status_code == 201
    assert full_run.json()["sample_count"] == 12

    # Error paths
    assert client.post("/api/runs", json={"name": "Bad", "model_id": 9999, "dataset_id": datasets[0]["id"]}).status_code == 404
    assert client.post("/api/runs", json={"name": "Bad", "model_id": models[0]["id"], "dataset_id": 9999}).status_code == 404
    assert client.get("/api/runs/99999").status_code == 404

    # Empty dataset error
    empty_ds = client.post("/api/datasets", json={"name": "Empty DS"}).json()
    assert (
        client.post("/api/runs", json={"name": "Empty Run", "model_id": models[0]["id"], "dataset_id": empty_ds["id"]}).status_code
        == 400
    )

    # Compare two seeded runs on same dataset
    runs = client.get("/api/runs").json()
    multi_runs = [r for r in runs if r["dataset_id"] == datasets[0]["id"]]
    diff = client.get(f"/api/runs/compare?baseline_id={multi_runs[-1]['id']}&candidate_id={multi_runs[0]['id']}")
    assert diff.status_code == 200
    assert diff.json()["verdict"] in ("improved", "regressed", "neutral")
    assert len(diff.json()["per_sample"]) >= 1

    assert client.get("/api/runs/compare?baseline_id=9999&candidate_id=1").status_code == 404


def test_ab_arena_leaderboard_and_submission(client):
    pair = client.get("/api/ab/next-pair?offset=0")
    assert pair.status_code == 200
    pdata = pair.json()
    assert pdata["model_a"]["id"] != pdata["model_b"]["id"]

    # Language-filtered pair
    fa_pair = client.get("/api/ab/next-pair?offset=1&language=fa")
    assert fa_pair.status_code == 200
    assert fa_pair.json()["sample"]["language"] == "fa"

    # Submit a new A/B judgment
    sub = client.post(
        "/api/ab/comparisons",
        json={
            "sample_id": pdata["sample"]["id"],
            "model_a_id": pdata["model_a"]["id"],
            "model_b_id": pdata["model_b"]["id"],
            "rater_id": "rater_pytest",
            "rater_type": "human",
            "winner": "A",
            "naturalness_pref": "A",
            "intelligibility_pref": "tie",
            "defect_tags_a": [],
            "defect_tags_b": ["hesitation"],
            "rationale": "Cleaner intonation on Model A.",
        },
    )
    assert sub.status_code == 201
    assert sub.json()["winner"] == "A"

    # Validation errors
    assert (
        client.post(
            "/api/ab/comparisons",
            json={
                "sample_id": pdata["sample"]["id"],
                "model_a_id": pdata["model_a"]["id"],
                "model_b_id": pdata["model_a"]["id"],
                "rater_id": "rater_x",
                "winner": "tie",
            },
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/ab/comparisons",
            json={
                "sample_id": 99999,
                "model_a_id": pdata["model_a"]["id"],
                "model_b_id": pdata["model_b"]["id"],
                "rater_id": "rater_x",
                "winner": "A",
            },
        ).status_code
        == 404
    )

    lb = client.get("/api/ab/leaderboard")
    assert lb.status_code == 200
    assert lb.json()["total_comparisons"] == 21

    cmps = client.get("/api/ab/comparisons?limit=5")
    assert cmps.status_code == 200
    assert len(cmps.json()) == 5


def test_text_eval_and_exports(client):
    ev = client.post(
        "/api/evaluate/text",
        json={
            "reference_transcript": "Bonjour votre rendez-vous est confirmé",
            "hypothesis_transcript": "Bonjour votre rendez-vous est confirmé",
            "language": "fr-CA",
            "snr_db": 29.0,
            "ttfa_ms": 220.0,
        },
    )
    assert ev.status_code == 200
    assert ev.json()["wer"] == 0.0
    assert ev.json()["mos_score"] >= 4.0

    runs = client.get("/api/runs").json()
    rid = runs[0]["id"]

    json_exp = client.get(f"/api/export/runs/{rid}?format=json")
    assert json_exp.status_code == 200
    assert json_exp.json()["id"] == rid

    csv_exp = client.get(f"/api/export/runs/{rid}?format=csv")
    assert csv_exp.status_code == 200
    assert "text/csv" in csv_exp.headers["content-type"]
    assert "sample_code,language,wer,cer" in csv_exp.text

    lb_json = client.get("/api/export/leaderboard?format=json")
    assert lb_json.status_code == 200
    assert len(lb_json.json()["leaderboard"]) == 4

    lb_csv = client.get("/api/export/leaderboard?format=csv")
    assert lb_csv.status_code == 200
    assert "elo_rating,win_rate" in lb_csv.text
