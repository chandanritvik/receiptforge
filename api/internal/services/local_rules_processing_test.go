package services

import (
	"testing"
	"time"

	"github.com/shopspring/decimal"

	"receipt-wrangler/api/internal/commands"
	"receipt-wrangler/api/internal/models"
)

func TestApplyLocalRulesBuildsReceiptAndSystemTask(t *testing.T) {
	service := ReceiptProcessingService{}

	settings := models.ReceiptProcessingSettings{
		BaseModel: models.BaseModel{ID: 42},
		AiType:    models.LOCAL_RULES,
	}

	result, err := service.applyLocalRules(
		commands.ReceiptProcessingResult{},
		`Corner Coffee Roasters
14 March 2024
Latte                     4.50
Croissant                 3.25
VAT 20%                   1.55
Total                     9.30`,
		"",
		false,
		settings,
	)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	if result.Receipt.Name != "Corner Coffee Roasters" {
		t.Errorf("name = %q, want Corner Coffee Roasters", result.Receipt.Name)
	}
	if !result.Receipt.Amount.Equal(decimal.RequireFromString("9.30")) {
		t.Errorf("amount = %s, want 9.30", result.Receipt.Amount)
	}
	if !result.Receipt.Tax.Equal(decimal.RequireFromString("1.55")) {
		t.Errorf("tax = %s, want 1.55", result.Receipt.Tax)
	}
	wantDate := time.Date(2024, time.March, 14, 0, 0, 0, 0, time.UTC)
	if !result.Receipt.Date.Equal(wantDate) {
		t.Errorf("date = %s, want %s", result.Receipt.Date, wantDate)
	}

	if result.ChatCompletionSystemTaskCommand.Status != models.SYSTEM_TASK_SUCCEEDED {
		t.Errorf("task status = %q, want SUCCEEDED", result.ChatCompletionSystemTaskCommand.Status)
	}
	if result.ChatCompletionSystemTaskCommand.AssociatedEntityId != 42 {
		t.Errorf("task entity id = %d, want 42", result.ChatCompletionSystemTaskCommand.AssociatedEntityId)
	}
	if result.RawResponse == "" {
		t.Error("raw response should contain the extracted JSON")
	}
}
