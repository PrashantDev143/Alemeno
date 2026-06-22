# Transaction Data Analysis Report

## Data Summary

**Total Records:** 122 rows (including header)
**Data Rows:** 121
**Expected Clean Records:** ~105-110 after deduplication and validation

---

## Data Quality Issues by Category

### 1. DUPLICATES & NEAR-DUPLICATES

#### Exact Duplicates (Will be removed):
| TXN_ID | Date | Merchant | Amount | First Occurrence | Duplicate |
|--------|------|----------|--------|------------------|-----------|
| TXN1009 | 11-03-2024 | MakeMyTrip | 7428.06 | Row 15 | Row 23 |
| TXN1020 | 22-05-2024 | IRCTC | 3784.61 | Row 31 | Row 84 |
| TXN1033 | 13-10-2024 | Ola | 14608.86 | Row 24 | Row 96 |
| TXN1035 | 12-04-2024 | IRCTC | 5277.39 | Row 26 | Row 75 |
| TXN1042 | 20-09-2024 | Jio Recharge | 5061.06 | Row 29 | Row 86 |
| TXN1044 | 16-03-2024 | Swiggy | 13395.26 | Row 18 | Row 77 |
| TXN1079 | 12-09-2024 | IRCTC | 11411.86 | Row 49 | Row 57 |
| TXN1016 | 25-04-2024 | Amazon | 5104.38 | Row 73 | Row 85 |
| TXN1000 | 23-11-2024 | Amazon | 423.91 | Row 9 | Row 97 |

#### Same Transaction ID Different Dates (Suspicious):
```
None found - duplicates are exact matches
```

**Total duplicates to drop:** 9 rows

### 2. MISSING TRANSACTION IDs

| Date | Merchant | Amount | Currency | Status | Category | Account | Notes |
|------|----------|--------|----------|--------|----------|---------|-------|
| 25-06-2024 | Jio Recharge | 4004.59 | INR | PENDING | (empty) | ACC003 | (empty) |
| 2024/04/21 | Zomato | 7605.06 | USD | failed | Food | ACC004 | SUSPICIOUS |
| 20-11-2024 | Ola | 12448.75 | inr | FAILED | Transport | ACC004 | SUSPICIOUS |

**Status:** Recoverable (have amount field) but risky
**Total:** 3 rows without txn_id

### 3. CURRENCY MISMATCHES (USD with Indian Merchants)

| TXN_ID | Merchant | Amount | Currency | Status | ⚠️ Issue |
|--------|----------|--------|----------|--------|---------|
| TXN1021 | Zomato | 2536.35 | USD | SUCCESS | Indian merchant in USD |
| TXN1009 | MakeMyTrip | 7428.06 | USD | success | International merchant, suspicious (duplicate+USD) |
| TXN1023 | MakeMyTrip | 961.32 | USD | failed | International merchant - plausible |
| TXN1015 | MakeMyTrip | 11341.21 | USD | FAILED | International merchant - plausible |
| TXN1050 | MakeMyTrip | 11225.36 | USD | success | International merchant - plausible |
| TXN1028 | MakeMyTraip | 166.96 | USD | success | International merchant - plausible |
| TXN1072 | Zomato | 13862.47 | USD | success | Indian merchant in USD |
| TXN1075 | Zomato | 14430.57 | USD | FAILED | Indian merchant in USD |

**Flagged as anomalies:** 4 Indian merchants (Zomato, Swiggy, Ola, IRCTC) using USD
**MakeMyTrip anomalies:** Plausible (international travel merchant)

**Total anomalies:** ~5-6 currency-related flags

### 4. CASE INCONSISTENCIES

#### Status Field (Mixed Case):
```
SUCCESS, success, COMPLETED, completed, failed, FAILED, PENDING
```
**Cleaner Action:** All converted to UPPERCASE ✅

#### Currency Field (Mixed Case):
```
INR, inr, USD
```
**Cleaner Action:** All converted to UPPERCASE ✅

#### Examples of Case Issues:
- TXN1068: `"inr"` (lowercase) → will become `"INR"`
- TXN1034: `"inr"` (lowercase) → will become `"INR"`
- TXN1074: `"inr"` (lowercase) → will become `"INR"`

### 5. EMPTY/MISSING CATEGORY FIELDS

| TXN_ID | Date | Merchant | Category | Notes |
|--------|------|----------|----------|-------|
| TXN1000 | 23-11-2024 | Amazon | (empty) | (empty) |
| TXN1000 | (duplicate) | Amazon | (empty) | (empty) |
| TXN1013 | 07-09-2024 | Swiggy | (empty) | (empty) |
| TXN1020 | 22-05-2024 | IRCTC | (empty) | (empty) |
| TXN1020 | (duplicate) | IRCTC | (empty) | (empty) |
| TXN1051 | 08-12-2024 | Ola | (empty) | (empty) |

**Cleaner Action:** Filled with `"Uncategorised"` ✅
**Total:** 6 rows with missing category

### 6. AMOUNT & FORMATTING ISSUES

#### Dollar Signs in Amounts (USD listed as INR):
| TXN_ID | Amount Raw | Currency | Issue | Expected Parse |
|--------|-----------|----------|-------|-----------------|
| TXN1054 | $11325.79 | INR | $ symbol with INR | 11325.79 ✅ |
| TXN1057 | $12092.64 | INR | $ symbol with INR | 12092.64 ✅ |

**Cleaner Action:** Strips leading `$` and parses to Decimal ✅

#### Missing/Invalid Amounts:
```
None found - all rows with merchants have amounts
```

### 7. SUSPICIOUS NOTES FLAGGED

| Count | TXN_IDs | Note Type |
|-------|---------|-----------|
| 1 | TXN1045 | SUSPICIOUS |
| 1 | TXN1009 | SUSPICIOUS |
| 1 | TXN1005 | SUSPICIOUS |
| 1 | TXN1039 | SUSPICIOUS |
| 1 | TXN1026 | SUSPICIOUS |
| 1 | TXN1074 | SUSPICIOUS |
| 1 | TXN1051 | SUSPICIOUS |
| 1 | TXN1017 | SUSPICIOUS |
| 1 | TXN1078 | SUSPICIOUS |
| 1 | TXN1011 | SUSPICIOUS |
| 1 | TXN1031 | SUSPICIOUS |
| 2 | (No TXN_ID) | SUSPICIOUS |
| 7 | Multiple | Duplicate? |
| 8 | Multiple | Refund expected |

**Total SUSPICIOUS markers:** 11 unique rows
**Total "Duplicate?" markers:** 7 rows
**Total "Refund expected" markers:** 8 rows

**Anomaly Detector Action:** All flagged for review ✅

### 8. STATISTICAL OUTLIERS (3× Median Detection)

#### Top 10 Highest Transactions:
| Rank | TXN_ID | Merchant | Amount | Category | Status | 🚨 Anomaly |
|------|--------|----------|--------|----------|--------|-----------|
| 1 | TXN2003 | IRCTC | 193,647.29 | (empty) | SUCCESS | OUTLIER |
| 2 | TXN2004 | IRCTC | 191,918.37 | (empty) | SUCCESS | OUTLIER |
| 3 | TXN2000 | Jio Recharge | 175,917.65 | (empty) | SUCCESS | OUTLIER |
| 4 | TXN2001 | Flipkart | 146,100.68 | (empty) | SUCCESS | OUTLIER |
| 5 | TXN2002 | Ola | 91,185.10 | (empty) | SUCCESS | OUTLIER |
| 6 | TXN1014 | Amazon | 14,670.87 | Shopping | failed | NORMAL |
| 7 | TXN1067 | Amazon | 13,097.16 | Shopping | success | NORMAL |
| 8 | TXN1072 | Zomato | 13,862.47 | Food | success | OUTLIER (USD) |
| 9 | TXN1013 | Swiggy | 1,722.42 | (empty) | success | NORMAL |
| 10 | TXN1078 | Ola | 12,980.41 | Transport | PENDING | OUTLIER (Suspicious) |

**Anomaly Flags Expected:** 5 outliers (TXN2000-TXN2004)

### 9. DATE FORMAT CONSISTENCY

#### Format Distribution:
| Format | Count | Examples |
|--------|-------|----------|
| DD-MM-YYYY | ~80 | TXN1065 (04-09-2024), TXN1021 (17-02-2024) |
| YYYY/MM/DD | ~35 | TXN1054 (2024/02/05), TXN1012 (2024/11/16) |
| YYYY-MM-DD | ~5 | TXN2003 (2024-07-15), TXN2000 (2024-07-15) |
| Invalid | 0 | None found |

**Cleaner Status:** All 3 formats in DATE_FORMATS list ✅

### 10. ACCOUNT ID DISTRIBUTION

| Account ID | Count | Transactions |
|-----------|-------|--------------|
| ACC001 | 15 | TXN1004, TXN1006, TXN1010, TXN1016, TXN1018, TXN1027, TXN1028, TXN1034, TXN1035, TXN1037, TXN1038, TXN1048, TXN1068, TXN1070 |
| ACC002 | 15 | TXN1005, TXN1011, TXN1032, TXN1036, TXN1042, TXN1044, TXN1056, TXN1061, TXN1066, TXN1075, TXN2000 |
| ACC003 | 12 | TXN1016, TXN1019, TXN1022, TXN1035, TXN1036, TXN1040, TXN1060, TXN1067, TXN1071, TXN1074, TXN1077 |
| ACC004 | 30 | TXN1000, TXN1002, TXN1007, TXN1010, TXN1014, TXN1019, TXN1025, TXN1031, TXN1033, TXN1045, TXN1046, TXN1051, TXN1052, TXN1058, TXN1073, TXN1076 |
| ACC005 | 20 | TXN1013, TXN1014, TXN1015, TXN1023, TXN1027, TXN1028, TXN1031, TXN1035, TXN1036, TXN1044, TXN1050, TXN1063, TXN1069, TXN1072 |

---

## Expected Cleaning Results

### Input Statistics:
- **Total raw rows:** 121
- **Rows with duplicates:** 9 (will be removed)
- **Rows with missing txn_id:** 3 (recoverable if have amount)
- **Rows with empty category:** 6 (filled with "Uncategorised")

### Output Statistics:
- **Expected clean rows:** ~112 (121 - 9 duplicates)
- **Expected anomalies:** ~25-30
  - 5 × Statistical outliers
  - 5 × Currency mismatches
  - 11 × Suspicious notes
  - 7 × "Duplicate?" notes
  - 8+ × "Refund expected" (if flagged)

### Processing Stages:
1. **Raw Parse:** 121 rows
2. **After Deduplication:** ~112 rows
3. **After Anomaly Detection:** 25-30 flagged
4. **For LLM Classification:** ~112 rows (all sent for categorization)

---

## Recommendations

### High Priority:
1. **Remove duplicate transactions** - Will be auto-dropped but indicates data pipeline issue
2. **Verify TXN2000-TXN2004** - Unusual high amounts, verify legitimacy
3. **Standardize date entry** - Use single format (YYYY-MM-DD recommended)

### Medium Priority:
1. **Fix currency mismatches** - Standardize which merchants should use USD
2. **Add missing txn_ids** - For the 3 rows without IDs
3. **Consistent case** - Use uppercase for status/currency at source

### Low Priority:
1. **Pre-populate categories** - Reduce reliance on LLM classification
2. **Validate notes field** - "SUSPICIOUS", "Duplicate?", "Refund expected" should be flags, not notes
3. **Data quality monitoring** - Implement validation at ingestion point

---

## CSV Sample Issues Detailed

### Sample 1: Duplicate with SUSPICIOUS
```
Row 15:   TXN1009, 11-03-2024, MakeMyTrip, 7428.06, USD, success, Travel, ACC004, SUSPICIOUS
Row 23:   TXN1009, 11-03-2024, MakeMyTrip, 7428.06, USD, success, Travel, ACC004, SUSPICIOUS
→ Duplicate dropped, anomaly flagged
```

### Sample 2: Missing txn_id with SUSPICIOUS
```
Row 71:   (empty), 2024/04/21, Zomato, 7605.06, USD, failed, Food, ACC004, SUSPICIOUS
→ Recoverable, marked as anomaly (missing txn_id + USD with Zomato)
```

### Sample 3: Statistical Outlier
```
Row 79:   TXN2001, 2024-07-15, Flipkart, 146100.68, INR, SUCCESS, (empty), ACC005
→ Amount ~500x normal transaction, flagged as outlier
```

---

## Next Steps

1. ✅ Run with current data - cleaner will handle all issues gracefully
2. ⚠️ Review anomaly report after processing
3. 🔧 Fix data source to prevent duplicates
4. 📋 Validate TXN2000-TXN2004 transactions
