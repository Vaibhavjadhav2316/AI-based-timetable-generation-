"""
OpenAI Integration Module for Advanced Timetable Generation
Provides GPT-powered intelligent recommendations and natural language processing
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
import openai
from openai import OpenAI
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

logger = logging.getLogger(__name__)

class OpenAITimetableAssistant:
    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize OpenAI client
        API key should be set as environment variable OPENAI_API_KEY
        """
        self.client = None
        self.api_key = api_key or os.getenv('OPENAI_API_KEY')
        
        if self.api_key:
            try:
                self.client = OpenAI(api_key=self.api_key)
                logger.info("OpenAI client initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize OpenAI client: {e}")
                self.client = None
        else:
            logger.warning("OpenAI API key not found. Set OPENAI_API_KEY environment variable.")
    
    def is_available(self) -> bool:
        """Check if OpenAI integration is available"""
        return self.client is not None
    
    def analyze_timetable_conflicts(self, timetable_data: Dict, constraints: Dict) -> Dict:
        """
        Use GPT to analyze timetable for potential conflicts and issues
        """
        if not self.is_available():
            return self._fallback_conflict_analysis()
        
        try:
            # Prepare timetable summary for GPT
            timetable_summary = self._prepare_timetable_summary(timetable_data, constraints)
            
            prompt = f"""
            Analyze this academic timetable for potential conflicts and optimization opportunities:

            {timetable_summary}

            Please provide:
            1. Conflict analysis (room double-booking, professor conflicts, etc.)
            2. Optimization suggestions
            3. Student welfare considerations (break distribution, workload balance)
            4. Resource utilization efficiency
            5. Overall quality score (1-10)

            Respond in JSON format with structured recommendations.
            """
            
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are an expert academic timetable analyzer. Provide detailed, actionable insights in JSON format."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=1000,
                temperature=0.3
            )
            
            # Parse GPT response
            gpt_analysis = response.choices[0].message.content
            
            # Try to parse as JSON, fallback to text analysis
            try:
                analysis_data = json.loads(gpt_analysis)
            except json.JSONDecodeError:
                analysis_data = {
                    "analysis": gpt_analysis,
                    "quality_score": 7.5,
                    "recommendations": ["Review GPT analysis for detailed insights"]
                }
            
            return {
                "success": True,
                "gpt_analysis": analysis_data,
                "analysis_timestamp": datetime.now().isoformat(),
                "model_used": "gpt-3.5-turbo"
            }
            
        except Exception as e:
            logger.error(f"OpenAI analysis failed: {e}")
            return self._fallback_conflict_analysis()
    
    def generate_smart_recommendations(self, timetable_data: Dict, user_feedback: str = "") -> Dict:
        """
        Generate intelligent recommendations using GPT
        """
        if not self.is_available():
            return self._fallback_recommendations()
        
        try:
            context = f"""
            Current timetable structure: {self._prepare_timetable_summary(timetable_data, {})}
            User feedback: {user_feedback}
            """
            
            prompt = f"""
            Based on this academic timetable and user feedback, provide smart recommendations:

            {context}

            Generate specific, actionable recommendations for:
            1. Schedule optimization
            2. Student engagement improvements
            3. Resource efficiency
            4. Faculty workload balance
            5. Break and rest period optimization

            Focus on practical, implementable suggestions. Respond in JSON format.
            """
            
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are an educational scheduling expert. Provide practical, research-backed recommendations."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=800,
                temperature=0.4
            )
            
            recommendations = response.choices[0].message.content
            
            try:
                rec_data = json.loads(recommendations)
            except json.JSONDecodeError:
                rec_data = {
                    "recommendations": [recommendations],
                    "priority": "medium"
                }
            
            return {
                "success": True,
                "gpt_recommendations": rec_data,
                "generated_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"OpenAI recommendations failed: {e}")
            return self._fallback_recommendations()
    
    def natural_language_query(self, query: str, timetable_data: Dict) -> Dict:
        """
        Handle natural language queries about the timetable
        """
        if not self.is_available():
            return {"success": False, "error": "OpenAI not available"}
        
        try:
            timetable_context = self._prepare_timetable_summary(timetable_data, {})
            
            prompt = f"""
            Answer this question about the academic timetable:
            
            Question: {query}
            
            Timetable Context:
            {timetable_context}
            
            Provide a helpful, accurate answer based on the timetable data.
            """
            
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a helpful timetable assistant. Answer questions clearly and accurately based on the provided timetable data."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=500,
                temperature=0.2
            )
            
            answer = response.choices[0].message.content
            
            return {
                "success": True,
                "query": query,
                "answer": answer,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Natural language query failed: {e}")
            return {
                "success": False,
                "error": f"Failed to process query: {str(e)}"
            }
    
    def optimize_schedule_with_gpt(self, current_schedule: Dict, optimization_goals: List[str]) -> Dict:
        """
        Use GPT to suggest schedule optimizations
        """
        if not self.is_available():
            return self._fallback_optimization()
        
        try:
            goals_text = ", ".join(optimization_goals)
            schedule_summary = self._prepare_timetable_summary(current_schedule, {})
            
            prompt = f"""
            Optimize this academic schedule to achieve these goals: {goals_text}
            
            Current Schedule:
            {schedule_summary}
            
            Provide specific optimization strategies:
            1. Time slot adjustments
            2. Subject redistribution
            3. Break optimization
            4. Resource reallocation
            5. Conflict resolution
            
            Include implementation priority and expected impact. Respond in JSON format.
            """
            
            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are an academic scheduling optimization expert. Provide detailed, actionable optimization strategies."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=1000,
                temperature=0.3
            )
            
            optimization_plan = response.choices[0].message.content
            
            try:
                plan_data = json.loads(optimization_plan)
            except json.JSONDecodeError:
                plan_data = {
                    "optimization_strategies": [optimization_plan],
                    "priority": "high",
                    "expected_impact": "medium"
                }
            
            return {
                "success": True,
                "optimization_plan": plan_data,
                "goals": optimization_goals,
                "generated_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"GPT optimization failed: {e}")
            return self._fallback_optimization()
    
    def _prepare_timetable_summary(self, timetable_data: Dict, constraints: Dict) -> str:
        """
        Prepare a concise summary of timetable data for GPT processing
        """
        summary = []
        
        # Basic structure info
        timetable = timetable_data.get('timetable', {})
        time_slots = timetable_data.get('time_slots', [])
        
        summary.append(f"Time slots: {len(time_slots)} slots per day")
        summary.append(f"Days: {list(timetable.keys())}")
        
        # Count subjects, rooms, professors
        subjects = set()
        rooms = set()
        professors = set()
        
        for day, day_schedule in timetable.items():
            for slot, slot_data in day_schedule.items():
                for division, assignment in slot_data.items():
                    if assignment.get('type') != 'Break':
                        subjects.add(assignment.get('subject', ''))
                        rooms.add(assignment.get('room', ''))
                        professors.add(assignment.get('professor', ''))
        
        summary.append(f"Subjects: {len(subjects)}")
        summary.append(f"Rooms: {len(rooms)}")
        summary.append(f"Professors: {len(professors)}")
        
        # Sample schedule structure
        if timetable:
            first_day = list(timetable.keys())[0]
            first_slots = list(timetable[first_day].keys())[:3]
            summary.append(f"Sample slots for {first_day}: {first_slots}")
        
        return "\n".join(summary)
    
    def _fallback_conflict_analysis(self) -> Dict:
        """Fallback analysis when OpenAI is not available"""
        return {
            "success": False,
            "fallback_analysis": {
                "quality_score": 7.0,
                "recommendations": [
                    "OpenAI integration not available - using basic analysis",
                    "Check for room double-bookings manually",
                    "Verify professor availability conflicts",
                    "Ensure adequate break distribution"
                ]
            },
            "note": "OpenAI API not available - using fallback analysis"
        }
    
    def _fallback_recommendations(self) -> Dict:
        """Fallback recommendations when OpenAI is not available"""
        return {
            "success": False,
            "fallback_recommendations": [
                "Distribute complex subjects in morning hours",
                "Ensure adequate breaks between intensive sessions",
                "Balance workload across days",
                "Optimize room utilization",
                "Consider student attention span patterns"
            ],
            "note": "OpenAI API not available - using fallback recommendations"
        }
    
    def _fallback_optimization(self) -> Dict:
        """Fallback optimization when OpenAI is not available"""
        return {
            "success": False,
            "fallback_optimization": {
                "strategies": [
                    "Review time slot distribution",
                    "Balance subject difficulty across days",
                    "Optimize break placement",
                    "Check resource utilization efficiency"
                ],
                "priority": "medium"
            },
            "note": "OpenAI API not available - using fallback optimization"
        }

# Global OpenAI assistant instance
openai_assistant = OpenAITimetableAssistant()
