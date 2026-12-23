# Catalog workflow

## ADDED Requirements

### Requirement: Create product with real API
The operator SHALL create a product using labelled SKU/name/description fields.
SKU is required and at most 64 characters, name is required and at most 200,
description is optional and at most 1000, matching ProductEndpoints.Validate.

#### Scenario: Creation succeeds
- GIVEN the catalog and an available API
- WHEN the operator submits valid data
- THEN exactly one POST is made and the returned product appears in the catalog
- AND success is visible and the dialog closes.

### Requirement: Accessible form and states
The client SHALL display loading, empty, success and recoverable error states.
The dialog SHALL trap keyboard focus, close on Escape when idle, and restore focus.

#### Scenario: Request is pending
- WHEN a valid form is submitted
- THEN a synchronous lock prevents another click or Enter from making a request
- AND inputs and dismissal are disabled until the mutation finishes.

#### Scenario: Invalid fields
- WHEN required fields are blank, or a field exceeds its limit
- THEN the client displays associated errors, focuses the first invalid field,
  and does not send a mutation.

#### Scenario: Server rejects a duplicate SKU
- WHEN the API returns 409 product_sku_duplicate
- THEN the dialog retains entered values and shows a meaningful error
- AND the operator can correct the SKU and submit again.

#### Scenario: Catalog cannot be loaded
- WHEN GET /api/products fails
- THEN an error and retry action are visible, without a false empty state.

### Requirement: Client verification
HTTP fixtures SHALL match actual API contracts; tests SHALL assert visible results.
One test SHALL cover the whole create flow, and a mutation check SHALL demonstrate
that disabling error rendering causes the corresponding test to fail.
