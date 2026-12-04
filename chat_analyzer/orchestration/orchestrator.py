from typing import Dict, Any, Optional, List
import json
from datetime import datetime

from ..analysis.analyzer import ChatAnalyzer
from ..models import AnalysisResult, Message

from .agents.metric_agent import MetricAgent
from .agents.evaluator_agent import EvaluatorAgent
from .agents.narrative_agent import NarrativeAgent

class AnalysisOrchestrator:
    """Orchestrates the chat analysis pipeline using separate agents for each phase."""
    
    def __init__(self):
        self.metric_agent = MetricAgent()
        self.evaluator_agent = EvaluatorAgent()
        self.narrative_agent = NarrativeAgent()
    
    def analyze(self, chat_data: List[Dict[str, Any]], participants: List[str]) -> Dict[str, Any]:
        """Run the complete analysis pipeline on chat data."""
        try:
            # Step 1: Parse chat_data into proper Message objects and get participants
            # Participants are derived from actual message senders to ensure accuracy
            messages = []
            actual_senders = {m['sender'] for m in chat_data}
            participants_set = actual_senders
            
            # Convert chat_data (dict format) to Message objects
            for item in chat_data:
                message = Message(
                    timestamp=datetime.fromisoformat(item['timestamp']),
                    sender=item['sender'],
                    content=item['content'],
                    raw_line=item['raw_line'],
                    is_question=item.get('is_question', False),
                    word_count=item.get('word_count', 0),
                    char_count=item.get('char_count', 0)
                )
                messages.append(message)
            
            # Step 2: Initialize ChatAnalyzer with parsed data
            standard_analyzer = ChatAnalyzer(
                messages=messages,
                participants=participants_set,
                segmentation_config=None,  # Use default config
                segmentation_result=None  # Use default segmentation
            )
            
            # Step 3: Run Metric Agent extraction
            raw_metrics = self.metric_agent.extract_metrics(standard_analyzer)
            
            # Step 4: Run Evaluator Agent for contextual analysis
            contextual_insights = self.evaluator_agent.evaluate(raw_metrics)
            
            # Step 4: Run Narrative Agent for report generation
            narrative_report = self.narrative_agent.generate_report(
                contextual_insights, raw_metrics
            )
            
            # Build comprehensive result
            result = {
                "metrics": raw_metrics,
                "insights": contextual_insights,
                "report": narrative_report,
                "metadata": {
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                    "participants": participants,
                    "total_messages": len(chat_data),
                    "orchestration_version": "2.0.0",
                    "agent_pipeline": {
                        "metric_agent": "extracted_raw_data",
                        "evaluator_agent": "applied_contextual_analysis", 
                        "narrative_agent": "generated_natural_language_report"
                    }
                }
            }
            
            return result
            
        except Exception as e:
            raise AnalysisError(f"Analysis orchestration failed: {str(e)}") from e
    
    def analyze_single_functionality(self, chat_data: List[Dict[str, Any]],
                                     participants: List[str],
                                     analysis_function_name: str) -> Dict[str, Any]:
        """Run analysis for a specific functionality (proof-of-concept)."""
        try:
            # Step 1: Parse chat_data into proper Message objects and get participants
            # Participants are derived from actual message senders to ensure accuracy
            messages = []
            actual_senders = {m['sender'] for m in chat_data}
            participants_set = actual_senders
            
            # Convert chat_data (dict format) to Message objects
            for item in chat_data:
                message = Message(
                    timestamp=datetime.fromisoformat(item['timestamp']),
                    sender=item['sender'],
                    content=item['content'],
                    raw_line=item['raw_line'],
                    is_question=item.get('is_question', False),
                    word_count=item.get('word_count', 0),
                    char_count=item.get('char_count', 0)
                )
                messages.append(message)
            
            # Step 2: Initialize ChatAnalyzer with parsed data
            standard_analyzer = ChatAnalyzer(
                messages=messages,
                participants=participants_set,
                segmentation_config=None,  # Use default config
                segmentation_result=None  # Use default segmentation
            )
            
            # Step 3: Get the specific analysis function
            analysis_method = getattr(standard_analyzer, analysis_function_name)
            
            # Step 4: Run Metric extraction for this specific function
            raw_metrics = self.metric_agent.extract_function_metrics(
                standard_analyzer, analysis_method
            )
            
            # Step 5: Run contextual evaluation for this function
            contextual_insights = self.evaluator_agent.evaluate_specific(
                raw_metrics, analysis_function_name
            )
            
            # Step 6: Generate narrative report for this function
            narrative_report = self.narrative_agent.generate_specific_report(
                contextual_insights, raw_metrics, analysis_function_name
            )
            
            return {
                "metrics": raw_metrics,
                "insights": contextual_insights,
                "report": narrative_report,
                "metadata": {
                    "timestamp": datetime.utcnow().isoformat() + "Z",
                    "participants": participants,
                    "analysis_function": analysis_function_name,
                    "orchestration_version": "2.0.0",
                    "mode": "single_functionality"
                }
            }
            
        except Exception as e:
            raise AnalysisError(f"Single functionality analysis failed: {str(e)}") from e
class AnalysisError(Exception):
    """Custom exception for analysis orchestration failures."""
    pass
