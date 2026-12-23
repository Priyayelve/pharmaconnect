members = [
    {
        "member_id": "M1001",
        "name": "Avery Johnson",
        "plan": "Standard Pharmacy Plan",
        "date_of_birth": "1988-04-12",
        "medications": [
            {
                "name": "Lisinopril",
                "strength": "10 mg",
                "status": "Active"
            }
        ],
        "claims": [
            {
                "claim_id": "C5001",
                "medication": "Lisinopril",
                "date": "2026-11-20",
                "status": "Paid",
                "copay": 12.00
            }
        ],
        "prior_authorizations": []
    },
    {
        "member_id": "M1002",
        "name": "Jordan Lee",
        "plan": "Premium Pharmacy Plan",
        "date_of_birth": "1992-07-08",
        "medications": [
            {
                "name": "Metformin",
                "strength": "500 mg",
                "status": "Active"
            },
            {
                "name": "Atorvastatin",
                "strength": "20 mg",
                "status": "Active"
            }
        ],
        "claims": [
            {
                "claim_id": "C5002",
                "medication": "Metformin",
                "date": "2026-12-01",
                "status": "Paid",
                "copay": 8.50
            },
            {
                "claim_id": "C5003",
                "medication": "Atorvastatin",
                "date": "2026-12-03",
                "status": "Rejected",
                "copay": 0
            }
        ],
        "prior_authorizations": [
            {
                "pa_id": "PA7001",
                "medication": "Atorvastatin",
                "status": "Pending"
            }
        ]
    },
    {
        "member_id": "M1003",
        "name": "Taylor Smith",
        "plan": "Basic Pharmacy Plan",
        "date_of_birth": "1984-10-19",
        "medications": [
            {
                "name": "Omeprazole",
                "strength": "20 mg",
                "status": "Active"
            }
        ],
        "claims": [],
        "prior_authorizations": [
            {
                "pa_id": "PA7002",
                "medication": "Omeprazole",
                "status": "Approved"
            }
        ]
    }
]