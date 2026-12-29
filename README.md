# Spatial Monitoring Backend

[![Tests](https://github.com/hsngiki17/Spatial-monitoring-Backend/actions/workflows/tests.yml/badge.svg)](https://github.com/hsngiki17/Spatial-monitoring-Backend/actions/workflows/tests.yml)

A *simplified* backend for *tracking construction progress against the design*, built and tested on a synthetic demo site.

You upload the design once, then add 3D scans and photos as the work goes on.\
Scans show what has been built and whether it is in the right place.\
Photos show cracks on the surface.\
You can then ask questions such as *"Which elements are out of place?"*, and the answers come only from those measurements.

> *Scope: a simplified version of a real site-monitoring system. It shows how these pieces fit together in one system:*
> - *REST API (FastAPI): takes uploads and serves results*
> - *PostgreSQL: stores projects, scans and element statuses*
> - *Basic 3D point-cloud steps: compare scans with the design*
> - *Small crack-detection model: trained and tested on public crack photos, not on real site photos*
> - *LLM agent: answers questions from the stored results*
>
> *The limitations compared with real sites are listed under Design decisions.*

![Scan of 15 December compared with the design](docs/scan_2026-12-15.png)

## Architecture

```mermaid
flowchart LR
    subgraph Ingest
        S["3D scan (.ply)"]
        P["Photo (normal or 360°)"]
        API["API<br/>app/main.py"]
    end
    subgraph Analyse
        G["*3 Geometry: downsample → align → compare<br/>core/geometry.py"]
        C["*5 Crack CNN<br/>core/cracks.py"]
    end
    subgraph Store
        DB[("*1 *2 *4 PostgreSQL<br/>app/models.py")]
        R["*6 Summary report<br/>app/reports.py"]
    end
    subgraph Ask
        T["Tools: get_summary · get_element · search_spec<br/>agent/tools.py"]
        A["*7 Site assistant (LangGraph)<br/>agent/agent.py"]
        Spec["Site spec<br/>docs/spec.md"]
    end
    S --> API
    P --> API
    API -->|background| G --> DB
    API --> C --> DB
    DB --> R --> T
    Spec --> T
    T <--> A
```

## API

| | Endpoint | What it does |
|---|---|---|
| \*1 | `POST /projects` | Create a project |
| \*2 | `POST /projects/{id}/design` | Upload the design: columns, walls and slabs |
| \*3 | `POST /projects/{id}/scans` | Upload a 3D scan (`.ply`). Returns at once (`202`) and is processed in the background |
| \*4 | `GET /scans/{id}` | Check whether a scan has finished processing |
| \*5 | `POST /elements/{id}/photos` | Upload a photo of an element (normal or 360°) and get its crack score |
| \*6 | `GET /projects/{id}/summary` | Get the progress report: element statuses, progress over time, problems |
| \*7 | `POST /projects/{id}/ask` | Ask the assistant a question, e.g. "Which elements are out of place?" |

*Each endpoint is one step of the site workflow, and every result is read back from one summary report, so people and the assistant always see the same numbers.*

## Results

*The first four checks run on the demo site, a small building with 14 designed elements scanned on 1 and 15 December. Because its true state is known, every result can be checked.*

| Check | Result |
|---|---|
| Status of every element in both scans | All correct, including scans that moved 36 cm and turned 5° (after alignment) |
| Column C-5 built 6 cm out of place | Flagged: 54 mm average deviation (tolerance: 20 mm) |
| Overall progress | 1 Dec: 50.0%<br>15 Dec: 92.9% |
| Site assistant (Gemini Flash) on 13 test questions | 13 / 13 correct |
| Crack classifier, same dataset (1,000 held-out tiles) | 99.9% |
| Crack classifier, outside photos ([DeepCrack](https://github.com/yhlleo/DeepCrack), 537 photos) | Finds 80% of cracked tiles, 2.4% false alarms |
| Time to analyse one scan (250,000 points), on a Windows PC | 3.0 s |
| Time to check one photo for cracks (12 MP), on the same PC | 1.5 s |

## Run

**Start the API and database** (Docker):
```bash
docker compose up --build          # API docs: http://127.0.0.1:8001/docs
```

**Make the demo data, run the tests and checks** (Python 3.14):
```bash
pip install -r requirements-dev.txt
python -m scripts.make_site        # demo design and two scans, in data/
python -m pytest                   # tests
python -m scripts.benchmark        # the speeds in Results
python -m scripts.real_scan        # loads and cleans a real depth-camera scan of a room (docs/real_scan.png)
python -m scripts.test_cracks_outside   # the crack model on outside photos (download link in the script)
python -m scripts.run_evals        # the assistant's 13 test questions (needs GOOGLE_API_KEY)
```

*On every push, GitHub Actions runs the tests, then starts the API with PostgreSQL and saves a project in it.*

**Try the demo** at http://127.0.0.1:8001/docs, following steps \*1 to \*7:
- Create a project.
- Upload `data/design.json`.
- Upload `data/scan_2026-12-01.ply`, then `data/scan_2026-12-15.ply`.
- Upload `tests/assets/crack.jpg` as a photo of an element.
- Open the summary, then ask *"Which elements are out of place?"*

**Site assistant:**
- Add `GOOGLE_API_KEY=your-key` to `.env` (free from Google AI Studio).
- Model: `LLM_MODEL`, default `google_genai:gemini-3.8-flash`. If it's busy, try `google_genai:gemini-3.5-flash-lite`.
- Without a key, the assistant replies "not configured" (error 503), and the rest still works.

## Design decisions

**1.** ***What:*** Compare scans against the design.\
***Why:*** The design already says what should be where, so points only need matching to known elements. Recognising elements in a raw scan is much harder.\
***How*** (`core/geometry.py`):
- *Voxel downsampling:* keeps one average point per **5 cm cube**, so later steps run faster without losing the shape.
- *Nearest-element assignment:* gives each point to the **closest designed element**.
- *Deviation:* the average distance of an element's points from its design, which shows whether it's in the **right place**.
- *Coverage with a KD-tree:* the share of an element's surface that has scan points within **10 cm**, which shows whether it's **built**. The KD-tree makes each "nearest point" lookup fast.
- *Status rules:* each element gets a status from its two numbers:
  - under 20% coverage → **not built**
  - 20–80% → **in progress**
  - over 80% → **built**
  - built but more than 20 mm off → **out of tolerance**

***Limitation:*** Anything not in the design, like scaffolding or on-site changes, is missed or matched to the wrong element.

**2.** ***What:*** Align each scan to the design before comparing.\
***Why:*** A scanner measures from where it stands, not from the design's origin. Even a **5 cm** shift gives correct elements the wrong status.\
***How*** (`align` in `core/geometry.py`):
- *ICP (Iterative Closest Point):* matches each point to the **closest design surface**, moves the scan to close the gaps, and repeats until it stops moving.
- *Trimming:* ignores the **worst 20%** of matches, so misplaced elements don't pull the scan.
- *Several starting positions:* keeps the **best fit**, so the scan doesn't lock onto the wrong side of a wall.

***Limitation:*** If the **whole building** is out of place, alignment hides it; real sites catch this with survey control points (markers at known positions). It also needs a roughly correct starting position: a scan that starts metres away, or a building that looks the same from several sides, can still be matched wrongly.

**3.** ***What:*** Give the assistant live site data through read-only tools, instead of training it on that data.\
***Why:*** Site data changes with **every scan**. Tools return the **latest exact result**; a trained model would be out of date and could invent numbers.\
***How*** (`agent/`):
- *Tools:* the LLM can only call **three read-only functions**: summary, one element, spec search.
- *LangGraph loop:* call a tool, read the result, repeat, for **at most 5 rounds**.
- *One tool at a time:* the LLM can ask for many at once, but they share **one database session**.
- *RAG with TF-IDF:* finds spec rules by **shared words**. With only 8 short sections, embeddings and a vector database aren't needed.
- *Checkable:* every answer lists its **tool calls**.

***Limitation:*** It can only answer what its tools cover, and it can still misread a number. TF-IDF misses synonyms, like "pillar" for "column".

**4.** ***What:*** Fine-tune a small pretrained model for cracks, instead of training one from scratch or using a large vision model.\
***Why:*** It already understands images, so **4,000 examples** were enough. It's also fast, free to run, and photos stay on our server.\
***How*** (`scripts/train_cracks.py`, `core/cracks.py`):
- *Fine-tuning:* MobileNetV3-Small stays frozen and only its **last layer** learns "crack" or "no crack".
- *Tiling:* each photo is cut into **227 px squares**, so thin cracks aren't lost by shrinking it.
- *ONNX:* the trained model runs **without PyTorch**, which keeps the server small.

***Limitation:*** It misses **1 in 5 cracked tiles** on outside photos, mostly thin cracks, so it's a first filter for an engineer, not a replacement. The 99.9% is optimistic: the dataset's 40,000 tiles come from only **458 photos**, so training and test tiles can come from the same photo. It's still untested on construction-site photos.

**5.** ***What:*** Analyse scans in the background, instead of making the upload wait.\
***Why:*** Real scans can take minutes, and a waiting request can **time out**. A separate job queue is safer, but it's more to run than a demo needs.\
***How*** (`app/main.py`, `app/processing.py`):
- *202 Accepted:* the upload returns a **scan ID** straight away.
- *FastAPI BackgroundTasks:* runs the analysis **after the reply is sent**.
- *Scan state:* pending → processing → **done** or **failed**, checked with `GET /scans/{id}`.

***Limitation:*** If the server restarts mid-scan, that job is lost and has to be uploaded again. Many scans at once would also slow the API, since both share one server.

## Next

***For the real world:***
- *Real scans:* test on **real LiDAR**, with people, scaffolding and blocked views in the way.
- *Real designs:* read **IFC files** (the standard format for building models), where elements aren't just simple boxes.
- *Survey control points:* align to **known markers on site**, so a whole building out of place is caught.
- *Crack model:* test and retrain on **real site photos**, split by photo so the score is honest.

***To scale:***
- *More scans at once:* a **job queue** with separate workers, so jobs survive a restart and don't slow the API.
- *Bigger scans:* process them **in chunks**, instead of loading a whole file into memory.
- *More elements:* a **spatial index**, so each point is checked against nearby elements only, not all of them.
- *More files:* **cloud storage** for scans and photos, instead of the server's own disk.
- *More documents:* **embeddings with pgvector**, so the assistant searches by meaning.

Crack data: Özgenel (2019), *Concrete Crack Images for Classification*, CC BY 4.0. Code: [MIT license](LICENSE).
