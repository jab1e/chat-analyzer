from typing import Dict, Any, List
import json
from ...analysis.analyzer import ChatAnalyzer
class MetricAgent:
    """
    Agent responsible for extracting raw metrics from chat data.
    
    It has no context or interpretation logic - just pure data extraction
    and basic formatting for consumption by other agents.
    """
    
    def extract_metrics(self, analyzer: ChatAnalyzer) -> Dict[str, Any]:
        """
        Extract all metrics from the analyzer.
        
        Args:
            analyzer: Initialized ChatAnalyzer instance
            
        Returns:
            Dictionary containing structured metrics
        """
        metrics = {}
        
        # Extract basic participant information
        metrics["participants"] = analyzer.participants
        metrics["segmentation_input_scope"] = analyzer.segmentation_input_scope
        metrics["message_store"] = analyzer.messages
        metrics["total_messages"] = len(analyzer.messages)
        
        # Extract analysis results using all analyzer methods
        analysis_results = {}
        analysis_methods = [
            "analyze_balance",
            "analyze_response_time", 
            "analyze_message_length",
            "analyze_questions",
            "analyze_repetition",
            "analyze_validation_seeking",
            "analyze_after_read",
            "analyze_emotion_timeline",
            "analyze_relationship_stage"
        ]
        
        for method_name in analysis_methods:
            try:
                if hasattr(analyzer, method_name):
                    method = getattr(analyzer, method_name)
                    analysis_result = method()
                    analysis_results[method_name] = self._extract_from_analysis_result(analysis_result)
            except Exception as e:
                # If an analysis method fails, log it but continue
                analysis_results[method_name] = {
                    "error": str(e),
                    "status": "failed"
                }
        
        metrics["analysis_results"] = analysis_results
        
        # Extract sender statistics
        metrics["sender_stats"] = analyzer.sender_stats
        
        return metrics
    
    def extract_function_metrics(self, analyzer: ChatAnalyzer, 
                                analysis_method) -> Dict[str, Any]:
        """
        Extract metrics for a specific analysis function (proof-of-concept).
        
        Args:
            analyzer: Initialized ChatAnalyzer instance
            analysis_method: The specific analysis method to run
            
        Returns:
            Dictionary containing metrics for the specific function
        """
        metrics = {}
        
        # Run the specific analysis
        analysis_result = analysis_method()
        
        # Extract metrics from the result
        metrics["analysis_result"] = self._extract_from_analysis_result(analysis_result)
        metrics["function_name"] = analysis_method.__name__
        
        return metrics
    
    def _extract_from_analysis_result(self, analysis_result) -> Dict[str, Any]:
        """
        Extract structured data from an AnalysisResult object.
        
        Args:
            analysis_result: AnalysisResult instance
            
        Returns:
            Dictionary containing extracted data
        """
        extracted = {}
        
        if analysis_result is None:
            return {"error": "Analysis result is None"}
        
        extracted["key"] = str(analysis_result.key)
        extracted["name"] = analysis_result.name
        extracted["description"] = analysis_result.description
        extracted["insight"] = analysis_result.insight
        extracted["recommendation"] = analysis_result.recommendation
        
        # Extract findings data
        if hasattr(analysis_result, 'findings') and analysis_result.findings:
            extracted["findings"] = analysis_result.findings
        
        # Extract evidence if present
        if hasattr(analysis_result, 'evidence') and analysis_result.evidence:
            extracted["evidence"] = analysis_result.evidence
            
        return extracted