// Package extraction implements a fully local, deterministic receipt and
// invoice parser. It turns OCR text (or the plain-text body of an emailed
// invoice) into the four fields ReceiptForge needs most: vendor, amount, date
// and tax.
//
// The parser deliberately uses no machine learning and no network calls. It is
// the engine behind the LOCAL_RULES receipt processing provider, which lets
// installations run entirely offline without paid AI APIs or model downloads.
package extraction

import (
	"regexp"
	"sort"
	"strings"
	"time"
	"unicode"

	"github.com/shopspring/decimal"
)

// Result is the outcome of a local extraction run. Confidence values are in
// the range 0..1 and are intended for UI hints, not for gating behaviour.
type Result struct {
	Vendor           string
	Amount           decimal.Decimal
	Tax              decimal.Decimal
	Date             time.Time
	Currency         string
	VendorConfidence float64
	AmountConfidence float64
	DateConfidence   float64
	TaxConfidence    float64
	// Warnings records fields the parser could not find. The caller decides
	// whether to prompt the user or accept a fallback.
	Warnings []string
}

// HasVendor reports whether a vendor name was found.
func (r Result) HasVendor() bool { return strings.TrimSpace(r.Vendor) != "" }

// HasAmount reports whether a non-zero total was found.
func (r Result) HasAmount() bool { return !r.Amount.IsZero() }

// HasDate reports whether a date was found.
func (r Result) HasDate() bool { return !r.Date.IsZero() }

// HasTax reports whether a tax amount was found.
func (r Result) HasTax() bool { return !r.Tax.IsZero() }

var (
	// A currency symbol or ISO code attached to a number, or a bare number.
	numberRe = regexp.MustCompile(`(?i)(?:USD|EUR|GBP|CAD|AUD|NZD|INR|JPY|CHF|SEK|NOK|DKK|SGD|HKD|ZAR|BRL|MXN|AED|PLN)\s*-?\d[\d\s.,]*|[-+]?[$€£¥₹]\s*\d[\d\s.,]*|[-+]?\(?\d[\d\s.,]*\)?`)

	percentRe = regexp.MustCompile(`\d+(?:[.,]\d+)?\s*%`)

	isoDateRe = regexp.MustCompile(`\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b`)
	// Numeric dates with the year last. The separator is captured so that
	// dot-separated dates can be treated as day-first (European style).
	numericDateRe = regexp.MustCompile(`\b(\d{1,2})([-/.])(\d{1,2})([-/.])(\d{2,4})\b`)
	monthFirstRe  = regexp.MustCompile(`(?i)\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b`)
	dayFirstRe    = regexp.MustCompile(`(?i)\b(\d{1,2})(?:st|nd|rd|th)?\s+(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?,?\s+(\d{4})\b`)

	currencySymbolRe = regexp.MustCompile(`[$€£¥₹]`)
	currencyCodeRe   = regexp.MustCompile(`(?i)\b(USD|EUR|GBP|CAD|AUD|NZD|INR|JPY|CHF|SEK|NOK|DKK|SGD|HKD|ZAR|BRL|MXN|AED|PLN)\b`)

	emailFromRe = regexp.MustCompile(`(?im)^\s*from:\s*"?([^"<\n]+?)"?\s*(?:<[^>]*>)?\s*$`)
)

var monthNumbers = map[string]time.Month{
	"jan": time.January, "january": time.January,
	"feb": time.February, "february": time.February,
	"mar": time.March, "march": time.March,
	"apr": time.April, "april": time.April,
	"may": time.May,
	"jun": time.June, "june": time.June,
	"jul": time.July, "july": time.July,
	"aug": time.August, "august": time.August,
	"sep": time.September, "sept": time.September, "september": time.September,
	"oct": time.October, "october": time.October,
	"nov": time.November, "november": time.November,
	"dec": time.December, "december": time.December,
}

// Extract parses text and returns the best vendor, total, tax and date it can
// find. now supplies the fallback year for dates that omit one and is used to
// reject implausible years.
func Extract(text string, now time.Time) Result {
	result := Result{Currency: detectCurrency(text)}
	if now.IsZero() {
		now = time.Now()
	}

	lines := splitLines(text)
	result.Vendor, result.VendorConfidence = extractVendor(lines)
	if result.Vendor == "" {
		result.Warnings = append(result.Warnings, "vendor not found")
	}

	result.Amount, result.AmountConfidence = extractAmount(lines)
	if result.Amount.IsZero() {
		result.Warnings = append(result.Warnings, "amount not found")
	}

	result.Tax, result.TaxConfidence = extractTax(lines)
	if result.Tax.IsZero() {
		result.Warnings = append(result.Warnings, "tax not found")
	}

	// A subtotal plus tax is a reliable total when no total line survived OCR.
	if result.Amount.IsZero() && !result.Tax.IsZero() {
		if subtotal, ok := extractLabeledAmount(lines, []string{"subtotal", "sub total", "sub-total", "net amount", "net total"}); ok {
			result.Amount = subtotal.Add(result.Tax)
			result.AmountConfidence = 0.5
			result.Warnings = append(result.Warnings, "amount derived from subtotal plus tax")
		}
	}

	result.Date, result.DateConfidence = extractDate(lines, text, now)
	if result.Date.IsZero() {
		result.Warnings = append(result.Warnings, "date not found")
	}

	return result
}

func splitLines(text string) []string {
	text = strings.ReplaceAll(text, "\r\n", "\n")
	text = strings.ReplaceAll(text, "\r", "\n")
	raw := strings.Split(text, "\n")
	lines := make([]string, 0, len(raw))
	for _, line := range raw {
		line = strings.TrimSpace(strings.Join(strings.Fields(line), " "))
		if line != "" {
			lines = append(lines, line)
		}
	}
	return lines
}

func extractVendor(lines []string) (string, float64) {
	// Emailed invoices usually carry the merchant in the From header, which is
	// far more reliable than the first body line.
	for _, line := range lines {
		if match := emailFromRe.FindStringSubmatch(line); len(match) == 2 {
			if vendor := cleanVendor(match[1]); vendor != "" {
				return vendor, 0.95
			}
		}
	}

	type candidate struct {
		name  string
		score float64
	}
	candidates := make([]candidate, 0, len(lines))

	for index, line := range lines {
		name := cleanVendor(line)
		if name == "" {
			continue
		}
		score := 1.0
		// Earlier lines are more likely to be the letterhead.
		score += 0.15 * float64(minInt(index, 5))
		if len(name) >= 3 && len(name) <= 45 {
			score += 0.5
		}
		lower := strings.ToLower(name)
		for _, suffix := range []string{" inc", " llc", " ltd", " limited", " gmbh", " co.", " corp", " corporation", " company", " store", " market", " cafe", " coffee", " restaurant", " pharmacy", " shop", " bakery", " hotel", " grill", " kitchen", " brewery", " services", " solutions", " consulting", " traders", " enterprises", " industries"} {
			if strings.HasSuffix(lower, suffix) || strings.Contains(lower, suffix+" ") {
				score += 1.5
				break
			}
		}
		candidates = append(candidates, candidate{name: name, score: score})
	}

	if len(candidates) == 0 {
		return "", 0
	}
	sort.SliceStable(candidates, func(i, j int) bool { return candidates[i].score > candidates[j].score })
	best := candidates[0]
	confidence := 0.45 + 0.08*float64(len(best.name))
	if confidence > 0.9 {
		confidence = 0.9
	}
	return best.name, confidence
}

func cleanVendor(line string) string {
	line = strings.TrimSpace(line)
	line = strings.Trim(line, "-_=*|:;,")
	line = strings.Join(strings.Fields(line), " ")
	if len(line) < 2 || len(line) > 90 {
		return ""
	}

	lower := strings.ToLower(line)
	if hasDate(line) || len(amountsInLine(line)) > 0 {
		return ""
	}

	// Labels, totals, payment rails and boilerplate are never the vendor.
	for _, bad := range []string{
		"receipt", "invoice", "tax invoice", "order", "statement", "quote",
		"total", "subtotal", "sub total", "sub-total", "balance", "amount",
		"tax", "vat", "gst", "hst", "pst", "qst", "cgst", "sgst", "igst", "mwst",
		"change", "cash", "card", "visa", "mastercard", "master card", "amex",
		"american express", "debit", "credit", "payment", "paid", "tendered",
		"thank you", "thanks", "welcome", "please", "customer", "cashier",
		"server", "table", "terminal", "transaction", "auth", "reference",
		"phone", "tel", "fax", "email", "www", "http", "address", "date",
		"time", "item", "qty", "quantity", "description", "price", "discount",
		"tip", "gratuity", "subtotal", "balance due", "amount due",
	} {
		if strings.Contains(lower, bad) {
			return ""
		}
	}

	// Street addresses and postal codes.
	for _, bad := range []string{" street", " st.", " road", " rd.", " avenue", " ave.", " boulevard", " blvd", " suite ", " floor ", " unit ", " p.o. box", " po box"} {
		if strings.Contains(lower, bad) {
			return ""
		}
	}
	if regexp.MustCompile(`(?i)\b\d{5}(?:-\d{4})?\b`).MatchString(line) {
		return ""
	}

	letters, digits := 0, 0
	for _, r := range line {
		switch {
		case unicode.IsLetter(r):
			letters++
		case unicode.IsDigit(r):
			digits++
		}
	}
	if letters < 2 || digits > letters {
		return ""
	}

	return line
}

func extractAmount(lines []string) (decimal.Decimal, float64) {
	// Most specific labels first.
	labels := []string{
		"grand total", "total due", "amount due", "balance due", "total amount",
		"amount payable", "total paid", "invoice total", "receipt total",
		"total",
	}
	if amount, ok := extractLabeledAmount(lines, labels); ok {
		return amount, 0.9
	}

	// No label: pick the largest currency-looking amount, ignoring tax lines
	// and percentages.
	var best decimal.Decimal
	var bestScore float64
	for _, line := range lines {
		if isTaxLine(line) || isSummaryNoiseLine(line) || isMaskedPaymentLine(line) || hasDate(line) {
			continue
		}
		for _, amount := range amountsInLine(line) {
			score := amount.Abs().InexactFloat64()
			if amount.IsNegative() {
				score *= 1.1
			}
			if score > bestScore {
				best, bestScore = amount, score
			}
		}
	}
	if bestScore > 0 {
		return best, 0.45
	}
	return decimal.Zero, 0
}

func extractLabeledAmount(lines []string, labels []string) (decimal.Decimal, bool) {
	for _, label := range labels {
		for _, line := range lines {
			lower := strings.ToLower(line)
			if !strings.Contains(lower, label) {
				continue
			}
			if isNonTotalLine(lower, label) {
				continue
			}
			amounts := amountsInLine(line)
			if len(amounts) == 0 {
				continue
			}
			// The right-most amount on a total line is normally the total.
			amount := amounts[len(amounts)-1]
			if strings.Contains(lower, "refund") || strings.Contains(lower, "credit") || strings.Contains(lower, "return") {
				amount = amount.Abs().Neg()
			}
			return amount, true
		}
	}
	return decimal.Zero, false
}

func isNonTotalLine(lower, label string) bool {
	if label == "total" {
		for _, bad := range []string{"subtotal", "sub total", "sub-total", "total tax", "tax total", "total savings", "total items", "total qty", "total quantity", "total discount", "total weight"} {
			if strings.Contains(lower, bad) {
				return true
			}
		}
	}
	return false
}

func isSummaryNoiseLine(line string) bool {
	lower := strings.ToLower(line)
	for _, bad := range []string{"phone", "tel:", "fax", "invoice", "order", "reference", "auth", "transaction", "qty", "quantity", "items", "item count", "loyalty", "points", "saving", "discount", "change", "tendered", "subtotal", "sub total", "sub-total", "net amount", "net total"} {
		if strings.Contains(lower, bad) {
			return true
		}
	}
	return false
}

// isMaskedPaymentLine filters card-tray lines that echo a masked card number.
// A plain "Card 7.75" line is a useful fallback total; "Visa ****1234" is not.
func isMaskedPaymentLine(line string) bool {
	if strings.Contains(line, "*") {
		return true
	}
	if regexp.MustCompile(`(?i)\bx{4,}\d{2,}\b`).MatchString(line) {
		return true
	}
	return len(onlyDigits(line)) >= 12
}

func extractTax(lines []string) (decimal.Decimal, float64) {
	var components []decimal.Decimal
	var totalTax *decimal.Decimal

	for _, line := range lines {
		if !isTaxLine(line) {
			continue
		}
		lower := strings.ToLower(line)
		if isTaxIdentifierLine(lower) {
			continue
		}

		cleaned := percentRe.ReplaceAllString(line, " ")
		amounts := amountsInLine(cleaned)
		if len(amounts) == 0 {
			continue
		}
		amount := amounts[len(amounts)-1].Abs()

		if strings.Contains(lower, "total tax") || strings.Contains(lower, "tax total") {
			value := amount
			totalTax = &value
			continue
		}
		components = append(components, amount)
	}

	if totalTax != nil {
		return *totalTax, 0.9
	}
	if len(components) == 0 {
		return decimal.Zero, 0
	}
	sum := decimal.Zero
	for _, component := range components {
		sum = sum.Add(component)
	}
	confidence := 0.85
	if len(components) > 1 {
		confidence = 0.75
	}
	return sum, confidence
}

func isTaxLine(line string) bool {
	lower := strings.ToLower(line)
	for _, keyword := range []string{"total tax", "tax total", "sales tax", "vat", "gst", "hst", "pst", "qst", "cgst", "sgst", "igst", "mwst", "ust", "tax"} {
		if strings.Contains(lower, keyword) {
			return true
		}
	}
	return false
}

func isTaxIdentifierLine(lower string) bool {
	for _, bad := range []string{"tax invoice", "tax id", "tax no", "tax number", "tax registration", "taxable", "tax rate", "tax code", "tax exempt", "vat no", "vat number", "vat reg", "gst no", "gst number", "gstin", "abn", "ein", "tax office"} {
		if strings.Contains(lower, bad) {
			return true
		}
	}
	return false
}

func extractDate(lines []string, text string, now time.Time) (time.Time, float64) {
	type candidate struct {
		date  time.Time
		score float64
	}
	candidates := make([]candidate, 0, 4)

	add := func(date time.Time, score float64) {
		if date.IsZero() {
			return
		}
		// Reject implausible years while allowing next-year invoices.
		if date.Year() < 2000 || date.Year() > now.Year()+1 {
			return
		}
		candidates = append(candidates, candidate{date: date, score: score})
	}

	for _, line := range lines {
		lineDates := datesInLine(line)
		if len(lineDates) == 0 {
			continue
		}
		score := 0.4
		lower := strings.ToLower(line)
		for _, label := range []string{"invoice date", "receipt date", "purchase date", "transaction date", "date of issue", "issued", "date"} {
			if strings.Contains(lower, label) {
				score = 0.9
				break
			}
		}
		for _, date := range lineDates {
			add(date, score)
		}
	}

	if len(candidates) == 0 {
		return time.Time{}, 0
	}

	sort.SliceStable(candidates, func(i, j int) bool { return candidates[i].score > candidates[j].score })
	best := candidates[0]
	date := time.Date(best.date.Year(), best.date.Month(), best.date.Day(), 0, 0, 0, 0, time.UTC)
	return date, best.score
}

func datesInLine(line string) []time.Time {
	dates := make([]time.Time, 0, 2)

	for _, match := range isoDateRe.FindAllStringSubmatch(line, -1) {
		year, month, day := atoi(match[1]), atoi(match[2]), atoi(match[3])
		if date, ok := safeDate(year, month, day); ok {
			dates = append(dates, date)
		}
	}
	for _, match := range numericDateRe.FindAllStringSubmatch(line, -1) {
		if match[2] != match[4] {
			continue
		}
		first, sep, second, year := atoi(match[1]), match[2], atoi(match[3]), atoi(match[5])
		if year < 100 {
			year += 2000
		}
		var month, day int
		// Dot-separated dates are day-first in most of the world; slash and
		// dash dates default to US month-first unless the day is unambiguous.
		if sep == "." || first > 12 {
			day, month = first, second
		} else {
			month, day = first, second
		}
		if date, ok := safeDate(year, month, day); ok {
			dates = append(dates, date)
		}
	}
	for _, match := range monthFirstRe.FindAllStringSubmatch(line, -1) {
		month, ok := monthNumbers[strings.ToLower(strings.TrimSuffix(match[1], "."))]
		if !ok {
			continue
		}
		if date, ok := safeDate(atoi(match[3]), int(month), atoi(match[2])); ok {
			dates = append(dates, date)
		}
	}
	for _, match := range dayFirstRe.FindAllStringSubmatch(line, -1) {
		month, ok := monthNumbers[strings.ToLower(strings.TrimSuffix(match[2], "."))]
		if !ok {
			continue
		}
		if date, ok := safeDate(atoi(match[3]), int(month), atoi(match[1])); ok {
			dates = append(dates, date)
		}
	}

	return dates
}

func hasDate(line string) bool {
	return len(datesInLine(line)) > 0
}

func safeDate(year, month, day int) (time.Time, bool) {
	if month < 1 || month > 12 || day < 1 || day > 31 {
		return time.Time{}, false
	}
	date := time.Date(year, time.Month(month), day, 0, 0, 0, 0, time.UTC)
	// time.Date normalises out-of-range days; reject the normalised value.
	if date.Year() != year || int(date.Month()) != month || date.Day() != day {
		return time.Time{}, false
	}
	return date, true
}

func amountsInLine(line string) []decimal.Decimal {
	// Drop percentages so "VAT 20%" does not look like a monetary amount.
	cleaned := percentRe.ReplaceAllString(line, " ")
	matches := numberRe.FindAllString(cleaned, -1)
	amounts := make([]decimal.Decimal, 0, len(matches))
	for _, match := range matches {
		value, ok := parseDecimal(match)
		if !ok {
			continue
		}
		// Ignore numbers that are clearly identifiers rather than money:
		// long digit runs without separators (phone, card, invoice numbers).
		digits := onlyDigits(match)
		if len(digits) > 8 && !strings.ContainsAny(match, ".,") {
			continue
		}
		amounts = append(amounts, value)
	}
	return amounts
}

func parseDecimal(raw string) (decimal.Decimal, bool) {
	s := strings.TrimSpace(raw)
	if s == "" {
		return decimal.Zero, false
	}

	negative := false
	if strings.HasPrefix(s, "(") && strings.HasSuffix(s, ")") {
		negative = true
	}
	if strings.HasPrefix(s, "-") || strings.HasPrefix(s, "(") {
		negative = true
	}

	s = strings.ReplaceAll(s, " ", "")
	s = strings.ReplaceAll(s, "\u00a0", "")
	s = strings.ReplaceAll(s, "'", "")
	s = strings.ReplaceAll(s, "$", "")
	s = strings.ReplaceAll(s, "€", "")
	s = strings.ReplaceAll(s, "£", "")
	s = strings.ReplaceAll(s, "¥", "")
	s = strings.ReplaceAll(s, "₹", "")
	s = strings.ToUpper(s)
	for _, code := range []string{"USD", "EUR", "GBP", "CAD", "AUD", "NZD", "INR", "JPY", "CHF", "SEK", "NOK", "DKK", "SGD", "HKD", "ZAR", "BRL", "MXN", "AED", "PLN"} {
		s = strings.ReplaceAll(s, code, "")
	}
	s = strings.TrimSpace(s)
	s = strings.TrimPrefix(s, "+")
	s = strings.TrimPrefix(s, "-")
	s = strings.TrimPrefix(s, "(")
	s = strings.TrimSuffix(s, ")")
	s = strings.TrimSpace(s)
	if s == "" {
		return decimal.Zero, false
	}

	lastComma := strings.LastIndex(s, ",")
	lastDot := strings.LastIndex(s, ".")
	switch {
	case lastComma >= 0 && lastDot >= 0:
		if lastComma > lastDot {
			// 1.234,56 -> decimal comma
			s = strings.ReplaceAll(s, ".", "")
			s = strings.Replace(s, ",", ".", 1)
			s = strings.ReplaceAll(s, ",", "")
		} else {
			// 1,234.56 -> decimal dot
			s = strings.ReplaceAll(s, ",", "")
		}
	case lastComma >= 0:
		if strings.Count(s, ",") == 1 && len(s)-lastComma-1 == 2 {
			s = strings.Replace(s, ",", ".", 1)
		} else {
			s = strings.ReplaceAll(s, ",", "")
		}
	case lastDot >= 0:
		if strings.Count(s, ".") > 1 {
			if len(s)-lastDot-1 == 2 {
				prefix := strings.ReplaceAll(s[:lastDot], ".", "")
				s = prefix + "." + s[lastDot+1:]
			} else {
				s = strings.ReplaceAll(s, ".", "")
			}
		}
	}

	if !regexp.MustCompile(`^\d+(?:\.\d+)?$`).MatchString(s) {
		return decimal.Zero, false
	}

	value, err := decimal.NewFromString(s)
	if err != nil {
		return decimal.Zero, false
	}
	if negative {
		value = value.Neg()
	}
	return value, true
}

func onlyDigits(s string) string {
	var b strings.Builder
	for _, r := range s {
		if unicode.IsDigit(r) {
			b.WriteRune(r)
		}
	}
	return b.String()
}

func detectCurrency(text string) string {
	upper := strings.ToUpper(text)
	// Explicit ISO codes win over symbols. Prefer the code that appears first
	// in the document when several are present (e.g. a USD total on an invoice
	// that mentions EUR in a footer).
	found := currencyCodeRe.FindAllString(upper, -1)
	if len(found) > 0 {
		return found[0]
	}

	switch {
	case strings.Contains(text, "€"):
		return "EUR"
	case strings.Contains(text, "£"):
		return "GBP"
	case strings.Contains(text, "₹"):
		return "INR"
	case strings.Contains(text, "¥"):
		return "JPY"
	case strings.Contains(text, "$"):
		return "USD"
	}
	return "USD"
}

func atoi(s string) int {
	value := 0
	for _, r := range s {
		if r < '0' || r > '9' {
			continue
		}
		value = value*10 + int(r-'0')
	}
	return value
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}
