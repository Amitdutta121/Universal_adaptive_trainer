/**
 * Notebook questions as the generator would draft them: an ordered list of cells, each with a
 * role. Everything here is hand-written mock content. TODO(real): `NotebookDraft` from the LLM.
 *
 * A task cell holds the starter the student sees (`source`), the `reference` solution, and one
 * plausible `wrong` attempt with the hidden test it fails, so sample submissions can be graded.
 */

export type CellRole = "instructions" | "setup" | "given" | "task" | "check" | "hidden_test";

export interface TaskCell {
  role: "task";
  id: string;
  taskId: string;
  source: string;
  reference: string;
  wrong: string;
  wrongFailure: { test: string; message: string };
}

export interface PlainCell {
  role: Exclude<CellRole, "task">;
  id: string;
  /** Which task a check or hidden test belongs to. */
  taskId?: string;
  source: string;
}

export type NotebookCell = TaskCell | PlainCell;

export interface NotebookTask {
  id: string;
  label: string;
  concept: string;
  hiddenTests: number;
}

export interface NotebookQuestion {
  id: string;
  title: string;
  subject: string;
  subtopic: string;
  difficulty: "easy" | "medium" | "hard";
  summary: string;
  packages: string[];
  tasks: NotebookTask[];
  /** Mock authoring checks. TODO(real): run by the backend validator. */
  checks: { label: string; ok: boolean }[];
  cells: NotebookCell[];
}

export const marker = (n: number) => `# TASK ${n} (keep this line)`;

const STANDARD_CHECKS = [
  { label: "Reference passes every hidden test", ok: true },
  { label: "Starter fails at least one self-check", ok: true },
  { label: "Imports within the course allowlist", ok: true },
  { label: "Every task has a self-check", ok: true },
];

const salesCsv = `CSV = """region,month,units,price
North,Jan,120,9.5
South,Jan,,9.5
North,Feb,135,9.0
East,Feb,90,
South,Feb,110,9.0
East,Mar,95,10.0
"""`;

export const NOTEBOOK_QUESTIONS: NotebookQuestion[] = [
  {
    id: "nb-sales",
    title: "Clean and summarise sales",
    subject: "Intro Data Science",
    subtopic: "Missing data and groupby",
    difficulty: "medium",
    summary:
      "A small sales table has gaps. Fill them, then total the **revenue per region**, largest first.",
    packages: ["pandas"],
    tasks: [
      { id: "t1", label: "Fill missing values", concept: "Handling missing data", hiddenTests: 2 },
      { id: "t2", label: "Revenue per region", concept: "groupby aggregation", hiddenTests: 2 },
    ],
    checks: STANDARD_CHECKS,
    cells: [
      {
        role: "instructions",
        id: "c1",
        source:
          "## Clean and summarise sales\n\nRun the setup cell, then complete each `TASK` cell. Run the check under each task before you submit.",
      },
      {
        role: "setup",
        id: "c2",
        source: `import io\nimport pandas as pd\n\n${salesCsv}\nsales = pd.read_csv(io.StringIO(CSV))\nsales`,
      },
      {
        role: "instructions",
        id: "c3",
        source:
          "### Task 1\nCopy `sales` into `clean`. Fill missing `units` with the **median** units and missing `price` with the **mean** price. Do not drop rows.",
      },
      {
        role: "task",
        id: "c4",
        taskId: "t1",
        source: `${marker(1)}\nclean = ...`,
        reference: `${marker(1)}\nclean = sales.copy()\nclean["units"] = clean["units"].fillna(clean["units"].median())\nclean["price"] = clean["price"].fillna(clean["price"].mean())`,
        wrong: `${marker(1)}\nclean = sales.dropna()`,
        wrongFailure: { test: "rows_kept", message: "clean has 4 rows; expected 6" },
      },
      {
        role: "check",
        id: "c5",
        taskId: "t1",
        source: `assert clean.isna().sum().sum() == 0, "clean still has missing values"\nassert len(clean) == len(sales), "do not drop rows"\nprint("Task 1 checks passed")`,
      },
      {
        role: "hidden_test",
        id: "c6",
        taskId: "t1",
        source: `assert clean.loc[1, "units"] == 110            # median fill\nassert abs(clean.loc[3, "price"] - 9.4) < 1e-9  # mean fill`,
      },
      {
        role: "instructions",
        id: "c7",
        source:
          "### Task 2\nAdd a `revenue` column (`units × price`) to `clean`. Store total revenue per region in `revenue_by_region`, sorted largest first.",
      },
      {
        role: "task",
        id: "c8",
        taskId: "t2",
        source: `${marker(2)}\nrevenue_by_region = ...`,
        reference: `${marker(2)}\nclean["revenue"] = clean["units"] * clean["price"]\nrevenue_by_region = (\n    clean.groupby("region")["revenue"].sum().sort_values(ascending=False)\n)`,
        wrong: `${marker(2)}\nclean["revenue"] = clean["units"] * clean["price"]\nrevenue_by_region = clean.groupby("region")["revenue"].sum()`,
        wrongFailure: {
          test: "sorted_descending",
          message: "first region is East (1796.0); expected North (2355.0)",
        },
      },
      {
        role: "check",
        id: "c9",
        taskId: "t2",
        source: `assert isinstance(revenue_by_region, pd.Series)\nassert set(revenue_by_region.index) == {"North", "South", "East"}\nprint("Task 2 checks passed")`,
      },
      {
        role: "hidden_test",
        id: "c10",
        taskId: "t2",
        source: `assert abs(revenue_by_region["North"] - 2355.0) < 1e-9\nassert list(revenue_by_region) == sorted(revenue_by_region, reverse=True)`,
      },
    ],
  },
  {
    id: "nb-zscores",
    title: "Vectorise a z-score",
    subject: "Intro Data Science",
    subtopic: "NumPy arrays",
    difficulty: "easy",
    summary: "Rewrite a loop-based z-score with NumPy so it works on a whole array at once.",
    packages: ["numpy"],
    tasks: [{ id: "t1", label: "Vectorised z-scores", concept: "Array arithmetic", hiddenTests: 3 }],
    checks: STANDARD_CHECKS,
    cells: [
      {
        role: "instructions",
        id: "c1",
        source:
          "## Vectorise a z-score\n\n`zscores_loop` works, but it is slow on large data. Write `zscores(arr)` that gives the same result **without a Python loop**.",
      },
      {
        role: "setup",
        id: "c2",
        source: `import numpy as np\n\nrng = np.random.default_rng(0)\nscores = rng.normal(70, 10, size=200)`,
      },
      {
        role: "given",
        id: "c3",
        source: `def zscores_loop(values):\n    mean = sum(values) / len(values)\n    var = sum((v - mean) ** 2 for v in values) / len(values)\n    return [(v - mean) / var ** 0.5 for v in values]`,
      },
      {
        role: "task",
        id: "c4",
        taskId: "t1",
        source: `${marker(1)}\ndef zscores(arr):\n    ...`,
        reference: `${marker(1)}\ndef zscores(arr):\n    arr = np.asarray(arr, dtype=float)\n    return (arr - arr.mean()) / arr.std()`,
        wrong: `${marker(1)}\ndef zscores(arr):\n    arr = np.asarray(arr, dtype=float)\n    return (arr - arr.mean()) / arr.std(ddof=1)`,
        wrongFailure: {
          test: "matches_population_std",
          message: "values differ from zscores_loop by up to 0.006 (ddof=1 uses the sample std)",
        },
      },
      {
        role: "check",
        id: "c5",
        taskId: "t1",
        source: `result = zscores(scores)\nassert isinstance(result, np.ndarray)\nassert result.shape == scores.shape\nprint("Task 1 checks passed")`,
      },
      {
        role: "hidden_test",
        id: "c6",
        taskId: "t1",
        source: `import dis\nother = rng.normal(0, 3, size=50)\nassert np.allclose(zscores(other), zscores_loop(list(other)))\nassert np.allclose(zscores([1, 2, 3]), [-1.2247449, 0, 1.2247449])\nassert not any(i.opname == "FOR_ITER" for i in dis.get_instructions(zscores)), "uses a loop"`,
      },
    ],
  },
  {
    id: "nb-histogram",
    title: "Plot a height histogram",
    subject: "Intro Data Science",
    subtopic: "Matplotlib basics",
    difficulty: "easy",
    summary:
      "Draw a labelled histogram of 500 heights. The plot is graded from the axes, not the picture.",
    packages: ["numpy", "matplotlib"],
    tasks: [{ id: "t1", label: "Labelled histogram", concept: "Histograms", hiddenTests: 3 }],
    checks: STANDARD_CHECKS,
    cells: [
      {
        role: "instructions",
        id: "c1",
        source:
          "## Plot a height histogram\n\nUse `fig, ax = plt.subplots()`. Draw `heights` with **20 bins**, title it `Height distribution` and label the x axis `Height (cm)`.",
      },
      {
        role: "setup",
        id: "c2",
        source: `import numpy as np\nimport matplotlib.pyplot as plt\n\nrng = np.random.default_rng(1)\nheights = rng.normal(170, 8, size=500)`,
      },
      {
        role: "task",
        id: "c3",
        taskId: "t1",
        source: `${marker(1)}\nfig, ax = plt.subplots()\n# draw the histogram on ax\n`,
        reference: `${marker(1)}\nfig, ax = plt.subplots()\nax.hist(heights, bins=20)\nax.set_title("Height distribution")\nax.set_xlabel("Height (cm)")\nax.set_ylabel("Count")`,
        wrong: `${marker(1)}\nfig, ax = plt.subplots()\nax.hist(heights)\nax.set_title("Height distribution")\nax.set_xlabel("Height (cm)")`,
        wrongFailure: { test: "bin_count", message: "histogram has 10 bars; expected 20" },
      },
      {
        role: "check",
        id: "c4",
        taskId: "t1",
        source: `assert len(ax.patches) > 0, "nothing drawn on ax"\nassert ax.get_title() == "Height distribution"\nprint("Task 1 checks passed")`,
      },
      {
        role: "hidden_test",
        id: "c5",
        taskId: "t1",
        source: `assert len(ax.patches) == 20\nassert sum(p.get_height() for p in ax.patches) == 500\nassert ax.get_xlabel() == "Height (cm)"`,
      },
    ],
  },
  {
    id: "nb-words",
    title: "Count word frequencies",
    subject: "Intro Python",
    subtopic: "Dictionaries",
    difficulty: "easy",
    summary:
      "Write a function that counts words in a sentence, ignoring case and trailing punctuation.",
    packages: [],
    tasks: [
      { id: "t1", label: "word_frequencies", concept: "Counting with dicts", hiddenTests: 3 },
    ],
    checks: STANDARD_CHECKS,
    cells: [
      {
        role: "instructions",
        id: "c1",
        source:
          "## Count word frequencies\n\nWrite `word_frequencies(text)`. Lower-case every word, strip `.,!?;:` from its ends, skip empty words, and return a dict of counts.",
      },
      {
        role: "task",
        id: "c2",
        taskId: "t1",
        source: `${marker(1)}\ndef word_frequencies(text):\n    ...`,
        reference: `${marker(1)}\ndef word_frequencies(text):\n    counts = {}\n    for word in text.lower().split():\n        word = word.strip(".,!?;:")\n        if word:\n            counts[word] = counts.get(word, 0) + 1\n    return counts`,
        wrong: `${marker(1)}\ndef word_frequencies(text):\n    counts = {}\n    for word in text.lower().split():\n        word = word.strip(".,!?;:")\n        counts[word] = counts.get(word, 0) + 1\n    return counts`,
        wrongFailure: {
          test: "punctuation_only",
          message: "word_frequencies(\"Wait !! what\") returned {'wait': 1, '': 1, 'what': 1}",
        },
      },
      {
        role: "check",
        id: "c3",
        taskId: "t1",
        source: `assert word_frequencies("The cat. The hat!") == {"the": 2, "cat": 1, "hat": 1}\nprint("Task 1 checks passed")`,
      },
      {
        role: "hidden_test",
        id: "c4",
        taskId: "t1",
        source: `assert word_frequencies("") == {}\nassert word_frequencies("Hi, hi HI") == {"hi": 3}\nassert word_frequencies("Wait !! what") == {"wait": 1, "what": 1}`,
      },
    ],
  },
  {
    id: "nb-moving-average",
    title: "Fix the moving average",
    subject: "Intro Python",
    subtopic: "Loops and slicing",
    difficulty: "medium",
    summary: "The moving average below drops its last window. Find the bug and fix it.",
    packages: [],
    tasks: [{ id: "t1", label: "Fix moving_average", concept: "Range bounds", hiddenTests: 3 }],
    checks: [
      ...STANDARD_CHECKS.slice(0, 1),
      { label: "Buggy starter fails the self-check", ok: true },
      ...STANDARD_CHECKS.slice(2),
    ],
    cells: [
      {
        role: "instructions",
        id: "c1",
        source:
          "## Fix the moving average\n\n`moving_average([1, 2, 3, 4], 2)` should return `[1.5, 2.5, 3.5]`, but it returns one value short. Fix the function in the task cell.",
      },
      {
        role: "task",
        id: "c2",
        taskId: "t1",
        source: `${marker(1)}\ndef moving_average(values, window):\n    result = []\n    for i in range(len(values) - window):\n        result.append(sum(values[i:i + window]) / window)\n    return result`,
        reference: `${marker(1)}\ndef moving_average(values, window):\n    result = []\n    for i in range(len(values) - window + 1):\n        result.append(sum(values[i:i + window]) / window)\n    return result`,
        wrong: `${marker(1)}\ndef moving_average(values, window):\n    result = []\n    for i in range(len(values)):\n        result.append(sum(values[i:i + window]) / window)\n    return result`,
        wrongFailure: {
          test: "no_partial_windows",
          message: "moving_average([1, 2, 3, 4], 2) returned [1.5, 2.5, 3.5, 2.0]",
        },
      },
      {
        role: "check",
        id: "c3",
        taskId: "t1",
        source: `assert moving_average([1, 2, 3, 4], 2) == [1.5, 2.5, 3.5]\nprint("Task 1 checks passed")`,
      },
      {
        role: "hidden_test",
        id: "c4",
        taskId: "t1",
        source: `assert moving_average([2, 4, 6], 3) == [4.0]\nassert moving_average([5, 7], 1) == [5.0, 7.0]\nassert moving_average([1, 2], 3) == []`,
      },
    ],
  },
  {
    id: "nb-baseline",
    title: "Fit and test a trend line",
    subject: "Intro Data Science",
    subtopic: "Simple linear regression",
    difficulty: "hard",
    summary:
      "Split study-hours data, fit a straight line on the training rows, and measure its error on the rest.",
    packages: ["numpy", "pandas"],
    tasks: [
      { id: "t1", label: "Train/test split", concept: "Holding out data", hiddenTests: 2 },
      { id: "t2", label: "Fit the line", concept: "Least-squares fit", hiddenTests: 2 },
      { id: "t3", label: "Test RMSE", concept: "Error metrics", hiddenTests: 1 },
    ],
    checks: STANDARD_CHECKS,
    cells: [
      {
        role: "instructions",
        id: "c1",
        source:
          "## Fit and test a trend line\n\nThree steps, each building on the last. Run the cells in order.",
      },
      {
        role: "setup",
        id: "c2",
        source: `import numpy as np\nimport pandas as pd\n\nstudy = pd.DataFrame({\n    "hours": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],\n    "score": [52, 55, 61, 64, 70, 73, 79, 82, 88, 91],\n})`,
      },
      {
        role: "instructions",
        id: "c3",
        source: "### Task 1\nPut the first 8 rows in `train` and the last 2 in `test`. Do not shuffle.",
      },
      {
        role: "task",
        id: "c4",
        taskId: "t1",
        source: `${marker(1)}\ntrain = ...\ntest = ...`,
        reference: `${marker(1)}\ntrain = study.iloc[:8]\ntest = study.iloc[8:]`,
        wrong: `${marker(1)}\ntrain = study.iloc[:8]\ntest = study.iloc[7:]`,
        wrongFailure: { test: "no_overlap", message: "row 7 is in both train and test" },
      },
      {
        role: "check",
        id: "c5",
        taskId: "t1",
        source: `assert len(train) == 8 and len(test) == 2\nprint("Task 1 checks passed")`,
      },
      {
        role: "hidden_test",
        id: "c6",
        taskId: "t1",
        source: `assert list(test.index) == [8, 9]\nassert set(train.index).isdisjoint(test.index)`,
      },
      {
        role: "instructions",
        id: "c7",
        source:
          "### Task 2\nFit `score ≈ slope × hours + intercept` on `train` with `np.polyfit`. Store `slope` and `intercept`.",
      },
      {
        role: "task",
        id: "c8",
        taskId: "t2",
        source: `${marker(2)}\nslope, intercept = ...`,
        reference: `${marker(2)}\nslope, intercept = np.polyfit(train["hours"], train["score"], 1)`,
        wrong: `${marker(2)}\nslope, intercept = np.polyfit(study["hours"], study["score"], 1)`,
        wrongFailure: {
          test: "fit_on_train_only",
          message: "slope is 4.45; a fit on train gives 4.43 (the line used the test rows)",
        },
      },
      {
        role: "check",
        id: "c9",
        taskId: "t2",
        source: `assert slope > 0\nprint("Task 2 checks passed")`,
      },
      {
        role: "hidden_test",
        id: "c10",
        taskId: "t2",
        source: `expected = np.polyfit(study["hours"][:8], study["score"][:8], 1)\nassert np.allclose([slope, intercept], expected)`,
      },
      {
        role: "instructions",
        id: "c11",
        source: "### Task 3\nPredict `test` scores with your line and store the root-mean-square error in `rmse`.",
      },
      {
        role: "task",
        id: "c12",
        taskId: "t3",
        source: `${marker(3)}\nrmse = ...`,
        reference: `${marker(3)}\npredicted = slope * test["hours"] + intercept\nrmse = float(np.sqrt(((test["score"] - predicted) ** 2).mean()))`,
        wrong: `${marker(3)}\npredicted = slope * test["hours"] + intercept\nrmse = float(((test["score"] - predicted) ** 2).mean())`,
        wrongFailure: { test: "rmse_value", message: "rmse is the mean squared error; take its square root" },
      },
      {
        role: "check",
        id: "c13",
        taskId: "t3",
        source: `assert isinstance(rmse, float) and rmse >= 0\nprint("Task 3 checks passed")`,
      },
      {
        role: "hidden_test",
        id: "c14",
        taskId: "t3",
        source: `pred = slope * test["hours"] + intercept\nassert abs(rmse - np.sqrt(((test["score"] - pred) ** 2).mean())) < 1e-9`,
      },
    ],
  },
];
