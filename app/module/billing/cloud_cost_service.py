"""
HOSPIGLOBAL - Cloud Cost Service
=================================
Service for monitoring infrastructure costs.
Currently mocked for demonstration purposes until AWS Cost Explorer is integrated.
"""

from typing import List, Dict, Any
from datetime import date, timedelta
import random

class CloudCostService:
    """
    Service to retrieve AWS infrastructure costs.
    """
    
    async def get_aws_costs(
        self, 
        start_date: date, 
        end_date: date
    ) -> Dict[str, Any]:
        """
        Get daily breakdown of AWS costs.
        MOCKED DATA for now.
        """
        days = (end_date - start_date).days + 1
        daily_costs = []
        
        services = ["EC2", "RDS", "S3", "Data Transfer", "Cognito"]
        total_cost = 0.0
        
        for i in range(days):
            day = start_date + timedelta(days=i)
            # Simulate cost fluctuation
            day_cost = 0.0
            service_breakdown = {}
            
            for service in services:
                # Random cost between $0.50 and $5.00 per service per day
                cost = round(random.uniform(0.5, 5.0), 2)
                service_breakdown[service] = cost
                day_cost += cost
            
            total_cost += day_cost
            
            daily_costs.append({
                "date": day,
                "total_usd": round(day_cost, 2),
                "services": service_breakdown
            })
            
        return {
            "start_date": start_date,
            "end_date": end_date,
            "total_period_usd": round(total_cost, 2),
            "currency": "USD",
            "daily_costs": daily_costs
        }

# Singleton
cloud_cost_service = CloudCostService()
