package extraction

import (
	"testing"
	"time"

	"github.com/shopspring/decimal"
)

func fixedNow() time.Time {
	return time.Date(2026, time.December, 7, 12, 0, 0, 0, time.UTC)
}

func TestExtractUSReceipt(t *testing.T) {
	text := `ACME HARDWARE STORE
123 Main St
Date: 03/14/2024

Cordless Drill       $79.00
Sandpaper            $12.75
Subtotal            $100.00
Sales Tax 8.25%       $8.25
TOTAL               $108.25
Visa ****1234       $108.25
Thank you for shopping!`

	result := Extract(text, fixedNow())

	if result.Vendor != "ACME HARDWARE STORE" {
		t.Errorf("vendor = %q, want ACME HARDWARE STORE", result.Vendor)
	}
	assertDecimal(t, "amount", result.Amount, "108.25")
	assertDecimal(t, "tax", result.Tax, "8.25")
	assertDate(t, result.Date, 2024, time.March, 14)
	if result.Currency != "USD" {
		t.Errorf("currency = %q, want USD", result.Currency)
	}
}

func TestExtractUKInvoice(t *testing.T) {
	text := `Blue Sky Consulting Ltd
Invoice Number: INV-2024-001
Invoice Date: 15/04/2024

Consulting services      £1,000.00
VAT 20%                    £200.00
Total Due:               £1,200.00`

	result := Extract(text, fixedNow())

	if result.Vendor != "Blue Sky Consulting Ltd" {
		t.Errorf("vendor = %q, want Blue Sky Consulting Ltd", result.Vendor)
	}
	assertDecimal(t, "amount", result.Amount, "1200.00")
	assertDecimal(t, "tax", result.Tax, "200.00")
	assertDate(t, result.Date, 2024, time.April, 15)
	if result.Currency != "GBP" {
		t.Errorf("currency = %q, want GBP", result.Currency)
	}
}

func TestExtractEuropeanInvoice(t *testing.T) {
	text := `Bäckerei Müller GmbH
Datum: 02.05.2024

Mehl                    4,00
Zucker                  2,50
MwSt 19%                3,80
SUMME                  23,80 €`

	result := Extract(text, fixedNow())

	if result.Vendor != "Bäckerei Müller GmbH" {
		t.Errorf("vendor = %q, want Bäckerei Müller GmbH", result.Vendor)
	}
	assertDecimal(t, "amount", result.Amount, "23.80")
	assertDecimal(t, "tax", result.Tax, "3.80")
	assertDate(t, result.Date, 2024, time.May, 2)
	if result.Currency != "EUR" {
		t.Errorf("currency = %q, want EUR", result.Currency)
	}
}

func TestExtractIndianInvoiceSumsComponentTaxes(t *testing.T) {
	text := `Sharma Traders
Invoice Date: 07-06-2024

Widgets                  ₹500.00
CGST 9%                   ₹45.00
SGST 9%                   ₹45.00
Grand Total              ₹590.00`

	result := Extract(text, fixedNow())

	if result.Vendor != "Sharma Traders" {
		t.Errorf("vendor = %q, want Sharma Traders", result.Vendor)
	}
	assertDecimal(t, "amount", result.Amount, "590.00")
	assertDecimal(t, "tax", result.Tax, "90.00")
	assertDate(t, result.Date, 2024, time.July, 6)
	if result.Currency != "INR" {
		t.Errorf("currency = %q, want INR", result.Currency)
	}
}

func TestExtractMonthNameDateAndNoLabelTotal(t *testing.T) {
	text := `Corner Coffee Roasters
14 March 2024

Latte                     4.50
Croissant                 3.25
Card                      7.75`

	result := Extract(text, fixedNow())

	if result.Vendor != "Corner Coffee Roasters" {
		t.Errorf("vendor = %q, want Corner Coffee Roasters", result.Vendor)
	}
	assertDecimal(t, "amount", result.Amount, "7.75")
	assertDate(t, result.Date, 2024, time.March, 14)
}

func TestExtractRefundIsNegative(t *testing.T) {
	text := `City Pharmacy
Date: 2024-02-01
Refund Total             $25.00`

	result := Extract(text, fixedNow())

	assertDecimal(t, "amount", result.Amount, "-25.00")
}

func TestExtractDerivesTotalFromSubtotalAndTax(t *testing.T) {
	text := `Office Depot
Date: 12/01/2023
Subtotal                 $50.00
VAT 20%                  $10.00`

	result := Extract(text, fixedNow())

	assertDecimal(t, "amount", result.Amount, "60.00")
	assertDecimal(t, "tax", result.Tax, "10.00")
}

func TestExtractEmailFromHeader(t *testing.T) {
	text := `From: "Northwind Supplies" <billing@northwind.example>
Subject: Invoice 8841
Date: 2024-06-18

Please find your invoice attached.
Total: $432.10`

	result := Extract(text, fixedNow())

	if result.Vendor != "Northwind Supplies" {
		t.Errorf("vendor = %q, want Northwind Supplies", result.Vendor)
	}
	assertDecimal(t, "amount", result.Amount, "432.10")
	assertDate(t, result.Date, 2024, time.June, 18)
}

func TestExtractMissingFieldsProducesWarnings(t *testing.T) {
	result := Extract("no useful data here", fixedNow())

	if result.HasAmount() || result.HasDate() {
		t.Fatalf("expected amount and date to be missing, got %+v", result)
	}
	if len(result.Warnings) < 2 {
		t.Errorf("warnings = %v, want at least 2", result.Warnings)
	}
}

func TestParseDecimal(t *testing.T) {
	cases := []struct {
		input string
		want  string
	}{
		{"$1,234.56", "1234.56"},
		{"1.234,56", "1234.56"},
		{"1 234,56", "1234.56"},
		{"(12.34)", "-12.34"},
		{"-12.34", "-12.34"},
		{"12,34", "12.34"},
		{"1,234", "1234"},
		{"USD 42.00", "42.00"},
		{"₹590.00", "590.00"},
	}
	for _, tc := range cases {
		got, ok := parseDecimal(tc.input)
		if !ok {
			t.Errorf("parseDecimal(%q) failed", tc.input)
			continue
		}
		assertDecimal(t, "parseDecimal("+tc.input+")", got, tc.want)
	}
}

func TestDateAmbiguityRules(t *testing.T) {
	cases := []struct {
		text string
		want time.Time
	}{
		{"Date: 03/14/2024", time.Date(2024, 3, 14, 0, 0, 0, 0, time.UTC)},
		{"Date: 14/03/2024", time.Date(2024, 3, 14, 0, 0, 0, 0, time.UTC)},
		{"Datum: 05.03.2024", time.Date(2024, 3, 5, 0, 0, 0, 0, time.UTC)},
		{"Date: 2024-03-05", time.Date(2024, 3, 5, 0, 0, 0, 0, time.UTC)},
	}
	for _, tc := range cases {
		result := Extract(tc.text, fixedNow())
		if !result.Date.Equal(tc.want) {
			t.Errorf("Extract(%q).Date = %s, want %s", tc.text, result.Date, tc.want)
		}
	}
}

func assertDecimal(t *testing.T, name string, got decimal.Decimal, want string) {
	t.Helper()
	expected := decimal.RequireFromString(want)
	if !got.Equal(expected) {
		t.Errorf("%s = %s, want %s", name, got, expected)
	}
}

func assertDate(t *testing.T, got time.Time, year int, month time.Month, day int) {
	t.Helper()
	want := time.Date(year, month, day, 0, 0, 0, 0, time.UTC)
	if !got.Equal(want) {
		t.Errorf("date = %s, want %s", got, want)
	}
}
