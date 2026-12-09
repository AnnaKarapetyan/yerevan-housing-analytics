# Yerevan Apartment Price Prediction

Predicting apartment sale prices in Yerevan from listings on [list.am](https://www.list.am).
The project covers the full workflow, end to end: custom data collection, cleaning, exploratory analysis, feature engineering, and model comparison.

**Final result** (Random Forest on log price per m², tested on 1,505 listings that appeared after the training data was collected):

| MAE | MAPE | Median error | Within 10% of price | Within 20% of price | R² |
|-----|------|--------------|---------------------|---------------------|----|
| 28.1k USD | 10.9% | 7.1% | 62.5% | 84.9% | 0.83 |

Baseline MAE 92k USD.
## Data

- Source: apartment sale listings from list.am,collected using the project’s Selenium and BeautifulSoup scrapers.
- **Collected every day:** a full snapshot on 2026-11-29 (about 19k listings), then the scraper was run daily until 2026-12-06. Each run adds only listings that are not in the file yet, so the later days contain **newly posted** listings. The date of every listing is saved in `scraped_at`.
- Two files: `apartments.csv` (main listing data) and `filters_long.csv` (extra filters such as renovation, furniture, elevator), merged on `item_id`.
- Main columns: price and currency, rooms, area, floor, total floors, district, construction type, renovation, new construction, furniture, elevator, seller type.
- Size: 21,112 raw listings, **17,599** after cleaning (16,094 for training, 1,505 for testing).
- Train/test split is **by scrape date**: train is the 2026-11-29 snapshot, test is everything scraped from 2026-11-30 to 2026-12-06 (8.6% of the data). This is closer to real use than a random split, because the model predicts prices for listings posted after it was trained.

### Scrapers

Both scrapers use Selenium (`undetected_chromedriver`) and BeautifulSoup. They are written to survive long runs:
- Random delays between pages, with a longer pause every 20 pages
- 3 attempts per page and an automatic browser restart if Chrome crashes
- A pause for manual captcha solving
- Progress saved after every page; rerunning continues from the existing CSV and skips listings that are already there. This makes daily collection possible.

| Script | What it does | Output |
|--------|--------------|--------|
| `src/scraper.py` | Goes through all result pages and reads each listing card: price, currency, rooms, area, floor, total floors, district, seller type, title, URL, scrape date. | `data/apartments.csv` |
| `src/scrape_filters.py` | Some features (construction type, renovation, new construction, elevator, furniture) are not shown on the listing card. This script runs the same search once per filter value and records which listings match each one. | `data/filters_long.csv` |

The card parser reads numbers by their position in the text, which breaks for studios and for decimal areas. These cases are found and fixed in the cleaning step of the notebook.

### Dataset

**The dataset is not included in this repository.** If you need it for research, study or your own project, please contact me (see [Contact](#contact)).

### Data preparation
The notebook merges the two datasets, converts prices to USD, corrects parser issues affecting studio listings, handles missing values, and removes invalid records and duplicate listings. Listings with decimal areas were excluded because of a parsing issue. Extreme price and area values were also reviewed and removed.
### Analysis 
Exploratory analysis examined price distributions and relationships between apartment characteristics and asking prices. The strongest numeric relationship was between area and price (Spearman correlation: 0.67). District, renovation, and construction type also showed meaningful price differences.

### Engineered features include:

- `is_first_floor`, `is_last_floor`, `floor_ratio`, `area_per_room`
- `district_ppm`: median price per m² of each district, **computed on train only**
- `street_enc`: street name extracted from the listing title, then encoded with a smoothed mean of log price per m² (computed on train only, to avoid leakage; unseen streets get the global mean)
- Rare construction types merged into broader groups; one-hot encoding for categorical columns

### Models
Target for the final model: log of price per m², then `exp(...) * area` to get the price.

| Version | Model | MAE (USD) | MAPE |
|---------|-------|-----------|------|
| baseline | Median train price | 92k | - |
| v1 | Random Forest on price | 32.4k | 13.6% |
| v2 | XGBoost | 37.3k | 15.6% |
| v3 | Random Forest on log(price), `max_features=0.5` | 32.1k | 12.9% |
| **v4 (final)** | **Random Forest on log(price per m²) + street encoding + floor features** | **28.1k** | **10.9%** |

Feature importance: in the first Random Forest `area` is the strongest feature (0.58); in the final model `street_enc` is the strongest (0.36), then `district_ppm` and the Kentron district.

## Limitations

- Prices are **asking prices** from listings, not final sale prices.
- The largest errors come from rare big flats (150-400 m², mostly Kentron), where the model has very few examples.
- The data covers about **one week** (2026-11-29 to 2026-12-06), so the model does not learn seasonality or long-term price trends.
- Rows with decimal area (621) were dropped, so the model is not trained on such listings.
- I did not open every listing page individually to scrape its full details, because that would have taken too many hours. Instead, I used the filter-based approach described above. It reduced the collection time by more than 10 times, but the trade-off is that some extra information available only on individual listing pages was not collected.
- Model versions were compared on the same test set, without a separate validation set, so the reported performance may be optimistic.


## Project structure

```
.
├── data/
│   ├── apartments.csv        # not in the repo, see Dataset
│   └── filters_long.csv      # not in the repo, see Dataset
├── src/
│   ├── scraper.py
│   ├── scrape_filters.py
│   └── yerevan_apartment_price_prediction.ipynb
└── README.md
```

## How to run

```bash
git clone https://github.com/AnnaKarapetyan/<repo-name>.git
cd <repo-name>
pip install numpy pandas matplotlib seaborn scikit-learn xgboost jupyter
pip install selenium undetected-chromedriver beautifulsoup4 lxml   #only for the scrapers
```

1. Get the data: either run the scrapers or contact me for the dataset.
2. Open `src/yerevan_apartment_price_prediction.ipynb`. Adjust the paths if needed.

## Contact

Need the dataset? Contact me:

- GitHub: [AnnaKarapetyan](https://github.com/AnnaKarapetyan)


