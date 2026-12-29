# Sankofa HealthVoice - Backend

**1st Place Winner - AmaliTech AWS Hackathon 2026**

Sankofa HealthVoice is an AI-powered healthcare intelligence platform designed for rural Ghana. It translates multilingual patient feedback (Twi/English) into real-time operational insights and critical alerts for hospital administrators.

This repository contains the **serverless backend** that powers the platform.

## Architecture

![Architecture](assets/architecture.png)

## AWS Services Used
- **API Gateway:** Exposes REST endpoints for the frontend dashboard.
- **AWS Lambda:** Handles the business logic (this repository).
- **Amazon Bedrock:** Handles AI translation, categorization, and severity detection of patient feedback.
- **DynamoDB:** Stores the feedback, translations, and resolution status.

## Core Features

1. **Admin Dashboard API (`GET /admin/complaints`)**
   - Fetch all complaints with optional filtering by `category`, `severity`, `status`, or `ward`.
   - Includes paginated DynamoDB scanning to handle large datasets (avoiding the 1MB limit).

2. **Resolution Tracking (`PUT /admin/complaints/{id}`)**
   - Allows hospital staff to update the status of a complaint (New, In Progress, Resolved, Ignored).
   - Dynamically attaches resolution notes, type, and the staff member's name when marked as "Resolved".

3. **Data Export (`GET /admin/export`)**
   - Generates and streams a CSV file of all complaints for offline reporting and hospital record-keeping.
   
## Screenshots

| Patient Portal | Admin Login |
| :---: | :---: |
| ![Patient feedback web portal](assets/frontend-patient.PNG) | ![Admin login screen](assets/admin-login.PNG) |

### Admin Dashboard
| View 1 | View 2 | View 3 |
| :---: | :---: | :---: |
| ![Dashboard 1](assets/dashboard1.jpg) | ![Dashboard 2](assets/dashboard2.jpg) | ![Dashboard 3](assets/dashboard3.jpg) |



## Running Locally

To test this Lambda handler locally using `pytest` or the AWS SAM CLI:

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   