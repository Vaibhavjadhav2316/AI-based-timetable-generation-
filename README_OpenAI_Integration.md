# OpenAI Integration for NEP Timetable Backend

## Overview
This project now includes advanced OpenAI integration to provide intelligent timetable analysis, recommendations, and natural language query capabilities.

## Features Added

### 🤖 AI-Powered Features
1. **Intelligent Timetable Analysis** - GPT analyzes your timetable for conflicts and optimization opportunities
2. **Smart Recommendations** - AI-generated suggestions for improving schedules
3. **Natural Language Queries** - Ask questions about your timetable in plain English
4. **Schedule Optimization** - AI-driven optimization strategies
5. **Conflict Detection** - Advanced conflict analysis using machine learning

### 🔧 Technical Implementation
- **Backend**: Flask API endpoints for OpenAI integration
- **Frontend**: Interactive UI with AI analysis modals
- **AI Models**: GPT-3.5-turbo for natural language processing
- **Fallback System**: Works with or without OpenAI API key

## Setup Instructions

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure OpenAI API Key
Create a `.env` file in the project root:
```bash
cp .env.example .env
```

Edit `.env` and add your OpenAI API key:
```
OPENAI_API_KEY=your_actual_api_key_here
```

### 3. Run the Application
```bash
python app.py
```

## New API Endpoints

### OpenAI Analysis
- **POST** `/api/openai/analyze-timetable`
- **POST** `/api/openai/smart-recommendations`
- **POST** `/api/openai/natural-query`
- **POST** `/api/openai/optimize-schedule`
- **GET** `/api/openai/status`

## Frontend Features

### AI Analysis Button (Purple)
- Analyzes current timetable using GPT
- Provides detailed conflict analysis
- Shows optimization suggestions

### Smart Tips Button (Green)
- Generates intelligent recommendations
- Includes natural language query interface
- Ask questions like "How can I improve student engagement?"

## Usage Examples

### Natural Language Queries
- "What time does Math class start on Monday?"
- "How many breaks are scheduled per day?"
- "Which rooms are most utilized?"
- "How can I reduce conflicts in the schedule?"

### AI Analysis Features
- Conflict detection and resolution
- Resource utilization optimization
- Student welfare considerations
- Faculty workload balancing

## Configuration Options

### Environment Variables
```bash
OPENAI_API_KEY=your_key_here
AI_MODEL=gpt-3.5-turbo
AI_MAX_TOKENS=1000
AI_TEMPERATURE=0.3
ENABLE_AI_FEATURES=true
```

## Fallback Behavior
- If OpenAI API key is not provided, the system uses fallback analysis
- All existing functionality continues to work
- Basic AI recommendations are still available

## Security Notes
- Never commit your actual API key to version control
- Use environment variables for sensitive configuration
- Monitor API usage to avoid unexpected charges

## Cost Considerations
- GPT-3.5-turbo is cost-effective for most use cases
- Typical analysis costs $0.001-0.002 per request
- Natural language queries are optimized for minimal token usage

## Troubleshooting

### Common Issues
1. **"OpenAI not available"** - Check API key configuration
2. **Analysis fails** - Verify internet connection and API key validity
3. **Slow responses** - Normal for complex analysis, usually 2-5 seconds

### Debug Mode
Set `FLASK_ENV=development` to see detailed error messages.

## Future Enhancements
- Voice-to-text query input
- Multi-language support
- Advanced scheduling algorithms
- Integration with calendar systems
- Student feedback analysis
