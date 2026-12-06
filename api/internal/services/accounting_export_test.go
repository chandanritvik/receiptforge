package services

import (
	"encoding/csv"
	"strings"
	"testing"
	"time"

	"github.com/shopspring/decimal"

	"receipt-wrangler/api/internal/models"
)

func sampleExportReceipts() []models.Receipt {
	return []models.Receipt{
		{
			BaseModel: models.BaseModel{ID: 7},
			Name:      "ACME Hardware Store",
			Amount:    decimal.RequireFromString("108.25"),
			Tax:       decimal.RequireFromString("8.25"),
			Date:      time.Date(2024, time.March, 14, 0, 0, 0, 0, time.UTC),
			GroupId:   3,
			Status:    models.RESOLVED,
			PaidByUser: models.User{
				DisplayName: "Alex Doe",
			},
			Categories: []models.Category{{Name: "Office"}},
			Tags:       []models.Tag{{Name: "reimbursable"}},
			ReceiptItems: []models.Item{
				{Name: "Drill", Amount: decimal.RequireFromString("79.00")},
				{Name: "Sandpaper", Amount: decimal.RequireFromString("12.75")},
			},
		},
	}
}

func parseCSV(t *testing.T, data []byte) [][]string {
	t.Helper()
	reader := csv.NewReader(strings.NewReader(string(data)))
	records, err := reader.ReadAll()
	if err != nil {
		t.Fatalf("invalid CSV: %v", err)
	}
	return records
}

func TestAccountingExportQuickBooks(t *testing.T) {
	service := NewAccountingExportService()
	data, filename, err := service.Build(models.EXPORT_QUICKBOOKS, sampleExportReceipts(), AccountingExportOptions{Currency: "USD"})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	if !strings.HasPrefix(filename, "receiptforge-quickbooks-") || !strings.HasSuffix(filename, ".csv") {
		t.Errorf("filename = %q, want receiptforge-quickbooks-YYYYMMDD.csv", filename)
	}

	records := parseCSV(t, data)
	wantHeader := []string{"Date", "Description", "Amount", "Account", "Class", "Location", "Customer", "Billable", "Tax", "Tax Code", "Memo"}
	assertRow(t, records[0], wantHeader)

	row := records[1]
	if row[0] != "03/14/2024" {
		t.Errorf("date = %q, want 03/14/2024", row[0])
	}
	if row[2] != "108.25" {
		t.Errorf("amount = %q, want 108.25", row[2])
	}
	if row[3] != "Uncategorized Expense" {
		t.Errorf("account = %q, want Uncategorized Expense", row[3])
	}
	if row[8] != "8.25" {
		t.Errorf("tax = %q, want 8.25", row[8])
	}
	if !strings.Contains(row[10], "ReceiptForge #7") {
		t.Errorf("memo = %q, want ReceiptForge #7", row[10])
	}
}

func TestAccountingExportXeroUsesNetAmount(t *testing.T) {
	service := NewAccountingExportService()
	data, filename, err := service.Build(models.EXPORT_XERO, sampleExportReceipts(), AccountingExportOptions{Currency: "CAD"})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	if !strings.HasPrefix(filename, "receiptforge-xero-") {
		t.Errorf("filename = %q, want receiptforge-xero-*", filename)
	}

	records := parseCSV(t, data)
	wantHeader := []string{"ContactName", "InvoiceNumber", "InvoiceDate", "DueDate", "Description", "Quantity", "UnitAmount", "AccountCode", "TaxType", "TaxAmount", "Currency"}
	assertRow(t, records[0], wantHeader)

	row := records[1]
	if row[0] != "ACME Hardware Store" {
		t.Errorf("contact = %q, want ACME Hardware Store", row[0])
	}
	if row[1] != "RF-7" {
		t.Errorf("invoice number = %q, want RF-7", row[1])
	}
	if row[6] != "100.00" {
		t.Errorf("unit amount = %q, want 100.00", row[6])
	}
	if row[8] != "Tax on Purchases" {
		t.Errorf("tax type = %q, want Tax on Purchases", row[8])
	}
	if row[9] != "8.25" {
		t.Errorf("tax amount = %q, want 8.25", row[9])
	}
	if row[10] != "CAD" {
		t.Errorf("currency = %q, want CAD", row[10])
	}
}

func TestAccountingExportGenericIncludesDimensions(t *testing.T) {
	service := NewAccountingExportService()
	data, _, err := service.Build(models.EXPORT_GENERIC, sampleExportReceipts(), AccountingExportOptions{})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	records := parseCSV(t, data)
	wantHeader := []string{"Date", "Reference", "Vendor", "Description", "Amount", "Tax", "Currency", "Category", "Tags", "PaidBy", "Status", "GroupId"}
	assertRow(t, records[0], wantHeader)

	row := records[1]
	if row[6] != "USD" {
		t.Errorf("currency = %q, want USD default", row[6])
	}
	if row[7] != "Office" {
		t.Errorf("category = %q, want Office", row[7])
	}
	if row[8] != "reimbursable" {
		t.Errorf("tags = %q, want reimbursable", row[8])
	}
	if row[9] != "Alex Doe" {
		t.Errorf("paid by = %q, want Alex Doe", row[9])
	}
}

func TestAccountingExportSanitizesFormulaInjection(t *testing.T) {
	receipts := sampleExportReceipts()
	receipts[0].Name = "=HYPERLINK(\"http://evil\")"

	service := NewAccountingExportService()
	data, _, err := service.Build(models.EXPORT_GENERIC, receipts, AccountingExportOptions{})
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	records := parseCSV(t, data)
	if !strings.HasPrefix(records[1][2], "'=") {
		t.Errorf("vendor = %q, want it prefixed with an apostrophe", records[1][2])
	}
}

func TestAccountingExportRejectsUnknownFormatAndBadCurrency(t *testing.T) {
	service := NewAccountingExportService()
	if _, _, err := service.Build(models.EXPORT_CSV, nil, AccountingExportOptions{}); err == nil {
		t.Error("expected an error for the legacy CSV archive format")
	}
	if _, _, err := service.Build(models.EXPORT_GENERIC, nil, AccountingExportOptions{Currency: "DOLLARS"}); err == nil {
		t.Error("expected an error for a non-ISO currency")
	}
}

func TestParseExportFormat(t *testing.T) {
	cases := map[string]models.ExportFormat{
		"":           models.EXPORT_CSV,
		"csv":        models.EXPORT_CSV,
		"quickbooks": models.EXPORT_QUICKBOOKS,
		"QBO":        models.EXPORT_QUICKBOOKS,
		"xero":       models.EXPORT_XERO,
		"generic":    models.EXPORT_GENERIC,
		"journal":    models.EXPORT_GENERIC,
	}
	for input, want := range cases {
		got, err := models.ParseExportFormat(input)
		if err != nil {
			t.Errorf("ParseExportFormat(%q) error: %v", input, err)
			continue
		}
		if got != want {
			t.Errorf("ParseExportFormat(%q) = %q, want %q", input, got, want)
		}
	}

	if _, err := models.ParseExportFormat("pdf"); err == nil {
		t.Error("expected an error for an unsupported format")
	}
}

func assertRow(t *testing.T, got, want []string) {
	t.Helper()
	if len(got) != len(want) {
		t.Fatalf("row has %d columns, want %d: %v", len(got), len(want), got)
	}
	for index := range want {
		if got[index] != want[index] {
			t.Errorf("column %d = %q, want %q", index, got[index], want[index])
		}
	}
}
