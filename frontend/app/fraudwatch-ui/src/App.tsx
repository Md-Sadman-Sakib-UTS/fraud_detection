import { FormEvent, useMemo, useState } from "react";

interface PredictionPayload {
  V1: number;
  V2: number;
  V3: number;
  V4: number;
  V5: number;
  Amount: number;
  Time: number;
}

interface PredictionResult {
  scores?: number[];
  threshold?: number;
  decisions?: string[];
  [key: string]: unknown;
}

const DEFAULT_PAYLOAD: PredictionPayload = {
  V1: -1.2,
  V2: 0.1,
  V3: 2.3,
  V4: 1.0,
  V5: -0.3,
  Amount: 100,
  Time: 3600,
};

function formatJson(obj: unknown): string {
  return JSON.stringify(obj, null, 2);
}

export default function App() {
  const apiUrl = import.meta.env.VITE_API_URL?.trim();
  const [form, setForm] = useState<PredictionPayload>(DEFAULT_PAYLOAD);
  const [extraJson, setExtraJson] = useState("{}");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PredictionResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const apiWarning = useMemo(() => {
    if (apiUrl) {
      return null;
    }
    return "VITE_API_URL is not set. Create a .env file with VITE_API_URL=<invoke-url> to enable live predictions.";
  }, [apiUrl]);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null);
    setResult(null);

    if (!apiUrl) {
      setError("API URL is not configured.");
      return;
    }

    let mergedPayload: Record<string, unknown> = { ...form };
    if (extraJson.trim()) {
      try {
        const parsed = JSON.parse(extraJson);
        if (typeof parsed === "object" && parsed !== null) {
          mergedPayload = { ...mergedPayload, ...parsed };
        } else {
          throw new Error("Additional JSON must be an object.");
        }
      } catch (parseError) {
        setError(`Invalid JSON in additional features: ${(parseError as Error).message}`);
        return;
      }
    }

    try {
      setLoading(true);
      const response = await fetch(apiUrl, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(mergedPayload),
      });

      if (!response.ok) {
        const text = await response.text();
        throw new Error(`API ${response.status}: ${text}`);
      }

      const data = (await response.json()) as PredictionResult;
      setResult(data);
    } catch (invokeError) {
      setError((invokeError as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app-shell">
      <h1>FraudWatch Live Scoring</h1>
      {apiWarning && <p className="api-banner">{apiWarning}</p>}

      <form onSubmit={handleSubmit}>
        <fieldset>
          <legend>Transaction Snapshot</legend>
          <label>
            Amount
            <input
              type="number"
              step="0.01"
              value={form.Amount}
              onChange={(event) => setForm({ ...form, Amount: Number(event.target.value) })}
            />
          </label>
          <label>
            Time (seconds since first transaction)
            <input
              type="number"
              step="1"
              value={form.Time}
              onChange={(event) => setForm({ ...form, Time: Number(event.target.value) })}
            />
          </label>
          <div style={{ display: "grid", gap: "0.75rem", gridTemplateColumns: "repeat(auto-fit, minmax(120px, 1fr))" }}>
            {(["V1", "V2", "V3", "V4", "V5"] as const).map((key) => (
              <label key={key}>
                {key}
                <input
                  type="number"
                  step="0.01"
                  value={form[key]}
                  onChange={(event) =>
                    setForm({ ...form, [key]: Number(event.target.value) } as PredictionPayload)
                  }
                />
              </label>
            ))}
          </div>
        </fieldset>

        <fieldset>
          <legend>Additional Features (optional JSON)</legend>
          <textarea
            value={extraJson}
            placeholder='{"V6": 0.0, "V7": 0.0}'
            onChange={(event) => setExtraJson(event.target.value)}
          />
        </fieldset>

        <button type="submit" disabled={loading}>
          {loading ? "Scoring…" : "Score Transaction"}
        </button>
      </form>

      {error && (
        <div className="output alert" role="alert">
          {error}
        </div>
      )}

      {result && (
        <div className="output">
          <h2 style={{ marginTop: 0 }}>Prediction</h2>
          <pre>{formatJson(result)}</pre>
        </div>
      )}
    </div>
  );
}
