# REMS - Test Cases

**Project:** Real Estate Management System (REMS)  
**Reference format:** Software Testing Help sample test-case structure  
**Testing types:** Functional, validation, UI, API, and database testing  
**Execution status:** Not run yet. Fill in Actual Result and Status after executing each test.

> These test cases are based on the currently inspected REMS implementation. A listed test is not proof that it has passed. Features that are placeholders are identified separately.

## 1. Login and Registration

**Preconditions:** The application and backend are running. For existing-user tests, a registered account is available.

| Test Case ID | Test Scenario | Preconditions | Test Data / Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-AUTH-001 | Register with valid details | Registration page is open | Enter a name, unique valid email, password of at least 8 characters, matching confirmation; submit. | Account is created and user is redirected to properties. | Not run | Not Run |
| TC-AUTH-002 | Submit registration with blank fields | Registration page is open | Leave required fields empty and submit. | Browser required-field validation prevents submission. | Not run | Not Run |
| TC-AUTH-003 | Register with invalid email | Registration page is open | Submit an invalid email address. | Invalid email is rejected by browser or backend validation. | Not run | Not Run |
| TC-AUTH-004 | Register with short password | Registration page is open | Enter a password shorter than 8 characters. | Registration is rejected with a password-length validation message. | Not run | Not Run |
| TC-AUTH-005 | Register with an existing email | An account already exists | Submit registration using the existing email. | Duplicate account is rejected with an appropriate error. | Not run | Not Run |
| TC-AUTH-006 | Confirm password mismatch | Registration page is open | Enter different values in Password and Confirm Password. | Registration is stopped and a mismatch message is shown. | Not run | Not Run |
| TC-AUTH-007 | Login with valid credentials | A registered account exists | Enter the correct email and password; submit. | User logs in and is redirected to properties. | Not run | Not Run |
| TC-AUTH-008 | Login with incorrect password | A registered account exists | Enter the registered email and an incorrect password. | Login is rejected and an error message is shown. | Not run | Not Run |
| TC-AUTH-009 | Login with empty fields | Login page is open | Leave email and password empty; submit. | Browser required-field validation prevents submission. | Not run | Not Run |
| TC-AUTH-010 | Logout | User is logged in | Click Logout. | Session ends and user is redirected to the home page. | Not run | Not Run |

## 2. Property Listing and Search

**Preconditions:** The application and backend are running. Property records are available in the database.

| Test Case ID | Test Scenario | Preconditions | Test Data / Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-PROP-001 | Display available properties | Properties page is open | Load the properties page. | Available property records are displayed. | Not run | Not Run |
| TC-PROP-002 | Search by property title | Property records exist | Enter an existing property title in the search box. | Matching property is displayed. | Not run | Not Run |
| TC-PROP-003 | Search by location | Property records have addresses or cities | Enter an existing city or address. | Properties matching the location are displayed. | Not run | Not Run |
| TC-PROP-004 | Filter by maximum price | Properties with different prices exist | Select a maximum price, e.g. Rs. 10,000,000. | Properties priced at or below the selected limit are displayed. | Not run | Not Run |
| TC-PROP-005 | Filter by property size | Properties with different Marla sizes exist | Select the 5 Marla+ or 10 Marla+ option. | Properties matching the size label should be displayed. Verify the current implementation: its comparison uses area_marla <= selected value, which appears inconsistent with the “+” label. | Not run | Not Run |
| TC-PROP-006 | Search for unavailable property | Properties page is open | Enter a title or location that does not exist. | “No matching properties found” is displayed. | Not run | Not Run |
| TC-PROP-007 | Load property images | Property records are available | Open the listing page. | Property image loads, or the configured fallback image is displayed. | Not run | Not Run |

## 3. Property Details and Gallery

**Preconditions:** Property records exist in the database.

| Test Case ID | Test Scenario | Preconditions | Test Data / Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-DETAIL-001 | Open valid property details | A valid property exists | Click a property card. | Correct property details are displayed. | Not run | Not Run |
| TC-DETAIL-002 | Open invalid property ID | Application is running | Open a property URL with an ID that does not exist. | “Property not found” message is displayed. | Not run | Not Run |
| TC-DETAIL-003 | Verify property information | A property exists | Check title, price, location, type, and listing type against the stored record. | Displayed information matches the property record. | Not run | Not Run |
| TC-DETAIL-004 | Navigate gallery images | Property detail page is open | Click Next and Previous image buttons. | Gallery image and photo counter update correctly. | Not run | Not Run |
| TC-DETAIL-005 | Display property description | Property has a description | Open its detail page. | Stored description is displayed. | Not run | Not Run |
| TC-DETAIL-006 | Display missing description | Property has no description | Open its detail page. | Default “No property description has been provided yet” text is displayed. | Not run | Not Run |

## 4. Property API and Database

**Preconditions:** Backend server and database are running. API requests can be sent using an API testing tool. Use valid test records and clean up test data where appropriate.

| Test Case ID | Test Scenario | Preconditions | Test Data / Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-DB-001 | Create property with valid data | Valid owner record exists | POST a property with owner_id, title, property_type, listing_type, price, address, and city. For rent, also provide a valid price_period. | Property is saved and API returns HTTP 201 with the new property. | Not run | Not Run |
| TC-DB-002 | Create property with missing fields | API is available | POST property data without a required field such as title or city. | API returns HTTP 400 and identifies missing fields. | Not run | Not Run |
| TC-DB-003 | Create property with invalid type | API is available | POST a property with an unsupported property_type. | API returns HTTP 400 with an unknown property type error. | Not run | Not Run |
| TC-DB-004 | Create property with negative price | API is available | POST a property with price -5000. | API returns HTTP 400 with a price validation error. | Not run | Not Run |
| TC-DB-005 | Create rental without price period | API is available | POST a rent listing without price_period. | API returns HTTP 400 with an invalid or missing price period error. | Not run | Not Run |
| TC-DB-006 | Update property information | A valid property exists | PATCH an existing property with a new title or price. | API returns HTTP 200 and updated information is saved. | Not run | Not Run |
| TC-DB-007 | Update with unknown field | A valid property exists | PATCH the property using an unsupported field. | API returns HTTP 400 and identifies unknown fields. | Not run | Not Run |
| TC-DB-008 | Delete existing property | A valid property exists | DELETE using an existing property ID. | API returns HTTP 200 and confirms successful deletion. | Not run | Not Run |
| TC-DB-009 | Delete nonexistent property | API is available | DELETE using an ID that does not exist. | API returns HTTP 404 with a property not found error. | Not run | Not Run |
| TC-DB-010 | Verify property data persistence | API is available | Create a property, then retrieve it using its returned ID. | Retrieved values match the values submitted during creation. | Not run | Not Run |

## 5. General UI and Validation

**Preconditions:** The application is running in a supported web browser.

| Test Case ID | Test Scenario | Preconditions | Test Data / Steps | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|---|
| TC-UI-001 | Check page navigation | Application is running | Open Home, Login, Register, and Properties pages using navigation links. | Correct pages open without navigation errors. | Not run | Not Run |
| TC-UI-002 | Check form alignment | Login and registration pages are available | Inspect input fields, headings, and buttons. | Form elements are aligned and readable. | Not run | Not Run |
| TC-UI-003 | Check password masking | Login or registration page is open | Type a password in the password field. | Password characters are masked. | Not run | Not Run |
| TC-UI-004 | Check available button actions | Relevant pages are open | Click implemented buttons such as Sign In, Create Account, Logout, and gallery controls. | Each implemented button performs its intended action. | Not run | Not Run |
| TC-UI-005 | Check responsive layout | Application is open | View pages at desktop, tablet, and mobile viewport sizes. | Content remains readable and usable at tested sizes. | Not run | Not Run |

## 6. Known Placeholder Features / Out of Scope

The inspected property-detail frontend currently displays placeholder alerts for these actions. They should not be marked as successfully implemented functional features:

- **Contact Agent:** currently displays a message that the functionality will be integrated later.
- **Schedule Visit:** currently displays a message that visit scheduling will be integrated later.
- **Buy Now:** currently displays a message that payment functionality is outside the prototype scope.

These can be added as separate future test cases after the corresponding features are implemented.

## Test Execution Summary

| Item | Count |
|---|---:|
| Authentication test cases | 10 |
| Property listing and search test cases | 7 |
| Property detail test cases | 6 |
| API and database test cases | 10 |
| UI test cases | 5 |
| **Total test cases** | **38** |

**Status definitions:**
- **Pass:** Actual result matches expected result.
- **Fail:** Actual result does not match expected result.
- **Not Run:** Test has not yet been executed.

**Important:** All test cases in this document are initially marked Not Run. Update the Actual Result and Status columns after testing the application.
