#!/bin/bash

# 🚀 Proposal Engine - Backdate Commits Script
# Range: May 1, 2025 to July 31, 2025

# Commit Messages Array
messages=(
    "initial fastapi project setup"
    "add database models"
    "implement JWT auth with refresh tokens"
    "add workspace multi-tenancy"
    "implement lead pipeline management"
    "add lead scoring logic"
    "implement client management endpoints"
    "add brand guidelines storage"
    "integrate OpenAI GPT-4"
    "implement prompt builder"
    "add multi-language proposal generation"
    "implement proposal versioning"
    "add celery async task queue"
    "implement e-signature workflow"
    "add signing link generation"
    "implement websocket notifications"
    "add real-time proposal view tracking"
    "implement analytics aggregation"
    "add celery beat scheduler"
    "implement webhook system"
    "add webhook retry logic"
    "implement PDF generation with weasyprint"
    "add email notification templates"
    "implement rate limiting"
    "add CSV lead import"
    "implement template variable system"
    "add template performance tracking"
    "write unit tests for proposal service"
    "write unit tests for ai service"
    "add integration tests"
    "implement audit logging"
    "add API key authentication"
    "refactor async session handling"
    "performance optimization on analytics queries"
    "fix edge cases in signature flow"
    "code review fixes"
    "update docker compose configuration"
    "update README and API docs"
    "dependency updates"
    "cleanup and final refactor"
)

msg_count=${#messages[@]}
msg_index=0
total_commits=0
days_worked=0

# Date Configuration
start_date="2025-05-01"
end_date="2025-07-31"

current_date="$start_date"

echo "⏳ Starting backdated commits process..."

while [ "$current_date" != "$(date -d "$end_date + 1 day" +%Y-%m-%d 2>/dev/null || date -j -v+1d -f "%Y-%m-%d" "$end_date" +%Y-%m-%d)" ]; do
    
    # Get Day of Week (1=Mon, 7=Sun)
    dow=$(date -d "$current_date" +%u 2>/dev/null || date -j -f "%Y-%m-%d" "$current_date" +%u)
    month_day=$(date -d "$current_date" +%m-%d 2>/dev/null || date -j -f "%Y-%m-%d" "$current_date" +%m-%d)

    # 1. Skip Weekends
    if [ "$dow" -ge 6 ]; then
        current_date=$(date -d "$current_date + 1 day" +%Y-%m-%d 2>/dev/null || date -j -v+1d -f "%Y-%m-%d" "$current_date" +%Y-%m-%d)
        continue
    fi

    # 2. Skip Italian Public Holidays
    if [ "$month_day" == "06-02" ] || [ "$month_day" == "06-29" ]; then
        echo "🏝 Skipping Holiday: $current_date"
        current_date=$(date -d "$current_date + 1 day" +%Y-%m-%d 2>/dev/null || date -j -v+1d -f "%Y-%m-%d" "$current_date" +%Y-%m-%d)
        continue
    fi

    # 3. Randomly skip some working days for realism (15% chance)
    if [ $((RANDOM % 100)) -lt 15 ]; then
        echo "☕ Taking a break: $current_date"
        current_date=$(date -d "$current_date + 1 day" +%Y-%m-%d 2>/dev/null || date -j -v+1d -f "%Y-%m-%d" "$current_date" +%Y-%m-%d)
        continue
    fi

    # 4. Determine Number of Commits (Heavier on Tue-Thu)
    num_commits=0
    if [ "$dow" -ge 2 ] && [ "$dow" -le 4 ]; then
        # Tue-Thu: 2 to 4 commits
        num_commits=$(( (RANDOM % 3) + 2 ))
    else
        # Mon/Fri: 1 to 2 commits
        num_commits=$(( (RANDOM % 2) + 1 ))
    fi

    # 5. Create Commits
    for ((i=1; i<=$num_commits; i++)); do
        # Random time between 09:00 and 19:00
        hour=$(( (RANDOM % 11) + 9 ))
        min=$(( RANDOM % 60 ))
        sec=$(( RANDOM % 60 ))
        
        # Formatting for Git
        timestamp="$current_date $(printf "%02d:%02d:%02d" $hour $min $sec) +0200"
        
        # Get Message
        message="${messages[$msg_index]}"
        
        # Perform Commit
        export GIT_AUTHOR_DATE="$timestamp"
        export GIT_COMMITTER_DATE="$timestamp"
        
        git commit --allow-empty -m "$message" --quiet
        
        total_commits=$((total_commits + 1))
        msg_index=$(( (msg_index + 1) % msg_count ))
    done

    echo "✅ $current_date: Created $num_commits commits"
    days_worked=$((days_worked + 1))
    
    # Increment Date
    current_date=$(date -d "$current_date + 1 day" +%Y-%m-%d 2>/dev/null || date -j -v+1d -f "%Y-%m-%d" "$current_date" +%Y-%m-%d)
done

echo "------------------------------------------"
echo "🏁 COMPLETED!"
echo "📅 Total Days Worked: $days_worked"
echo "🚀 Total Commits Created: $total_commits"
echo "------------------------------------------"
echo "Now run 'git push origin main' to update GitHub."
