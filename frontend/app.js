/**
 * Agentic Profile Matching - Frontend Controller
 */

// Global App State
let currentThreadId = null;
let activeCandidates = [];
let activeRequirements = null;

// DOM Elements
const jdTextarea = document.getElementById('jd-textarea');
const sourceBtn = document.getElementById('source-btn');
const btnText = document.getElementById('btn-text');
const btnLoader = document.getElementById('btn-loader');

const chatInput = document.getElementById('chat-input');
const chatSendBtn = document.getElementById('chat-send-btn');
const chatMessages = document.getElementById('chat-messages');
const resetSessionBtn = document.getElementById('reset-session-btn');

const dashboardEmptyState = document.getElementById('dashboard-empty-state');
const dashboardResults = document.getElementById('dashboard-results');

const mustHavesTags = document.getElementById('must-haves-tags');
const niceHavesTags = document.getElementById('nice-haves-tags');
const reqExperienceBadge = document.getElementById('req-experience-badge');

const shortlistGrid = document.getElementById('shortlist-grid');
const comparisonMatrixBody = document.getElementById('comparison-matrix-body');

const candidateModal = document.getElementById('candidate-modal');
const modalCandidateName = document.getElementById('modal-candidate-name');
const modalCandidateBody = document.getElementById('modal-candidate-body');
const closeModalBtn = document.querySelector('.close-modal-btn');

// Initialize App
function init() {
    sourceBtn.addEventListener('click', startSourcing);
    chatSendBtn.addEventListener('click', sendChatFeedback);
    chatInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') sendChatFeedback();
    });
    resetSessionBtn.addEventListener('click', resetSession);
    closeModalBtn.addEventListener('click', closeModal);
    
    // Close modal if clicking outside content
    window.addEventListener('click', (e) => {
        if (e.target === candidateModal) closeModal();
    });
    
    console.log("Agentic Profile Matching Dashboard Initialized.");
}

// Reset Session State
function resetSession() {
    if (confirm("Are you sure you want to reset the current sourcing session? All chat history and active shortlists will be cleared.")) {
        currentThreadId = null;
        activeCandidates = [];
        activeRequirements = null;
        
        jdTextarea.value = "";
        jdTextarea.disabled = false;
        sourceBtn.disabled = false;
        setButtonLoading(false);
        
        chatInput.value = "";
        chatInput.disabled = true;
        chatSendBtn.disabled = true;
        
        // Reset chat
        chatMessages.innerHTML = `
            <div class="message system-message">
                <p>Welcome! Drop a job description above to start candidate matching. Once sourced, you can request re-rankings (e.g. <em>"Actually, Node.js is now a Must-Have"</em>) or ask comparison questions (e.g. <em>"Why did Alex score higher than Bob?"</em>) directly in this chat.</p>
            </div>
        `;
        
        // Show empty state
        dashboardResults.classList.add('hidden');
        dashboardEmptyState.classList.remove('hidden');
    }
}

// Start Sourcing Session
async function startSourcing() {
    const jd = jdTextarea.value.trim();
    if (!jd) {
        alert("Please paste a Job Description raw text first.");
        return;
    }
    
    setButtonLoading(true);
    jdTextarea.disabled = true;
    
    appendChatMessage('system', `<i class="fa-solid fa-sync fa-spin"></i> Parsing Job Description and sourcing profiles from database...`);
    
    try {
        const response = await fetch('/api/sourcing/start', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ jd })
        });
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Server error while sourcing candidates.");
        }
        
        const data = await response.json();
        currentThreadId = data.thread_id;
        activeCandidates = data.candidates || [];
        activeRequirements = data.requirements;
        
        // Render panels
        renderRequirements(activeRequirements);
        renderShortlist(activeCandidates);
        renderComparisonMatrix(data.report_markdown);
        
        // Toggle view
        dashboardEmptyState.classList.add('hidden');
        dashboardResults.classList.remove('hidden');
        
        // Enable chat controls
        chatInput.disabled = false;
        chatSendBtn.disabled = false;
        chatInput.placeholder = "Request refinements or ask comparisons...";
        
        // Success chat notification
        appendChatMessage('agent', `🎉 **Sourcing Complete!** I evaluated the database and retrieved the top candidates matching your criteria. Under the hood, the LangGraph multi-stage funnel parsed the job requirements, filtered down to 5 candidates, and generated deep scoring recommendations.<br><br>You can now ask questions about the rankings (e.g. <em>"Why did Alex Rivera rank higher than Bob Chen?"</em>) or dynamically adjust requirements (e.g. <em>"Node.js is now a Must-Have"</em>).`);
        
    } catch (err) {
        console.error(err);
        appendChatMessage('system', `<span style="color: var(--status-rejected);"><i class="fa-solid fa-circle-exclamation"></i> Sourcing Failed: ${err.message}</span>`);
        jdTextarea.disabled = false;
    } finally {
        setButtonLoading(false);
        sourceBtn.disabled = true; // Sourcing initiated, further modifications are done via chat
    }
}

// Handle Chat Refinements & Compare Questions
async function sendChatFeedback() {
    const text = chatInput.value.trim();
    if (!text || !currentThreadId) return;
    
    // Clear chat input
    chatInput.value = "";
    appendChatMessage('user', text);
    
    // Check if it is a comparison question
    const comparisonMatch = detectComparisonRequest(text);
    if (comparisonMatch) {
        await handleComparisonQuery(comparisonMatch.candA, comparisonMatch.candB);
        return;
    }
    
    // Check if it is a general question (contains ? or starts with query words)
    const isQuestion = text.includes('?') || 
                       /^(why|who|what|how|where|is|are|can|explain|compare|describe|list|show|does)/i.test(text);
                       
    if (isQuestion) {
        await handleChatAssistantQuery(text);
        return;
    }
    
    // Regular requirements refinement
    chatInput.disabled = true;
    chatSendBtn.disabled = true;
    appendChatMessage('system', `<i class="fa-solid fa-sync fa-spin"></i> Refining requirements and re-ranking shortlist...`);
    
    try {
        const response = await fetch('/api/sourcing/refine', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ feedback: text, thread_id: currentThreadId })
        });
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Server error refinement.");
        }
        
        const data = await response.json();
        activeCandidates = data.candidates || [];
        activeRequirements = data.requirements;
        
        // Re-render panels
        renderRequirements(activeRequirements);
        renderShortlist(activeCandidates);
        renderComparisonMatrix(data.report_markdown);
        
        // Build agent update message
        let updateMsg = `⚙️ **Requirements Refined & Candidates Re-ranked.**`;
        if (data.rank_changes && data.rank_changes.length > 0) {
            updateMsg += `<div class="rank-updates-list">`;
            data.rank_changes.forEach(change => {
                const isRose = change.includes('rose') || change.includes('entered');
                const icon = isRose ? '<i class="fa-solid fa-arrow-trend-up"></i>' : '<i class="fa-solid fa-arrow-trend-down"></i>';
                const itemClass = isRose ? 'rose' : 'fell';
                // Simple markdown highlight to bold tag conversion
                const cleanedChange = change.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
                updateMsg += `<div class="rank-change-item ${itemClass}">${icon} <span>${cleanedChange}</span></div>`;
            });
            updateMsg += `</div>`;
        } else {
            updateMsg += `<br><br>The candidate scores were updated, but the ranking order of the shortlist remains unchanged. Check out the candidate cards for updated metrics.`;
        }
        
        appendChatMessage('agent', updateMsg);
        
    } catch (err) {
        console.error(err);
        appendChatMessage('system', `<span style="color: var(--status-rejected);"><i class="fa-solid fa-circle-exclamation"></i> Refinement Failed: ${err.message}</span>`);
    } finally {
        chatInput.disabled = false;
        chatSendBtn.disabled = false;
        chatInput.focus();
    }
}

// Handle General Sourcing Assistant Questions
async function handleChatAssistantQuery(question) {
    chatInput.disabled = true;
    chatSendBtn.disabled = true;
    appendChatMessage('system', `<i class="fa-solid fa-brain fa-spin"></i> Reasoning about your question...`);
    
    try {
        const response = await fetch('/api/sourcing/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question, thread_id: currentThreadId })
        });
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Server error while answering question.");
        }
        
        // Remove the loader system message
        const lastMsg = chatMessages.lastElementChild;
        if (lastMsg && lastMsg.classList.contains('system-message') && lastMsg.innerHTML.includes('Reasoning')) {
            chatMessages.removeChild(lastMsg);
        }
        
        const data = await response.json();
        const htmlAnswer = parseMarkdownToHTML(data.answer);
        appendChatMessage('agent', htmlAnswer);
        
    } catch (err) {
        console.error(err);
        appendChatMessage('system', `<span style="color: var(--status-rejected);"><i class="fa-solid fa-circle-exclamation"></i> Error: ${err.message}</span>`);
    } finally {
        chatInput.disabled = false;
        chatSendBtn.disabled = false;
        chatInput.focus();
    }
}

// Detect if query is a side-by-side comparison question
function detectComparisonRequest(text) {
    const lowerText = text.toLowerCase();
    const isCompareWord = lowerText.includes('why') || 
                          lowerText.includes('compare') || 
                          lowerText.includes('vs') || 
                          lowerText.includes('versus') || 
                          lowerText.includes('higher') || 
                          lowerText.includes('lower') || 
                          lowerText.includes('better') ||
                          lowerText.includes('rank') ||
                          lowerText.includes('score') ||
                          lowerText.includes('differentiator');
                          
    if (!isCompareWord || activeCandidates.length === 0) return null;
    
    // Scan text for candidate names that are in our active list
    // Or mock candidates that we know about in general (like Alex Rivera, Bob Chen, Charlie Davis, etc.)
    const candidatesFound = [];
    
    activeCandidates.forEach(c => {
        const parts = c.name.toLowerCase().split(' ');
        // Check if full name or any name part of length > 2 is included
        const matchesName = lowerText.includes(c.name.toLowerCase()) || 
                            parts.some(p => p.length > 2 && lowerText.includes(p));
        if (matchesName) {
            candidatesFound.push(c.name);
        }
    });
    
    // Fallback search in general list of mock database names if shortlist is refined
    const generalNames = ["Alex Rivera", "Bob Chen", "Charlie Davis", "Dana Lee", "Emma Watson", "Frank Miller"];
    generalNames.forEach(name => {
        if (!candidatesFound.includes(name)) {
            const parts = name.toLowerCase().split(' ');
            const matchesName = lowerText.includes(name.toLowerCase()) || 
                                parts.some(p => p.length > 2 && lowerText.includes(p));
            if (matchesName) {
                candidatesFound.push(name);
            }
        }
    });
    
    // If we have at least 2 candidates identified, perform comparison!
    if (candidatesFound.length >= 2) {
        return {
            candA: candidatesFound[0],
            candB: candidatesFound[1]
        };
    }
    
    return null;
}

// Handle Comparison Questions directly via explain API
async function handleComparisonQuery(candA, candB) {
    chatInput.disabled = true;
    chatSendBtn.disabled = true;
    appendChatMessage('system', `<i class="fa-solid fa-magnifying-glass-chart fa-spin"></i> Analyzing differentiators between **${candA}** and **${candB}**...`);
    
    try {
        const url = `/api/sourcing/explain?cand_a=${encodeURIComponent(candA)}&cand_b=${encodeURIComponent(candB)}&thread_id=${currentThreadId}`;
        const response = await fetch(url);
        
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Failed to compare candidates.");
        }
        
        const data = await response.json();
        const htmlContent = parseMarkdownToHTML(data.comparison_markdown);
        appendChatMessage('agent', htmlContent);
        
    } catch (err) {
        console.error(err);
        appendChatMessage('system', `<span style="color: var(--status-rejected);"><i class="fa-solid fa-circle-exclamation"></i> Comparison Failed: ${err.message}</span>`);
    } finally {
        chatInput.disabled = false;
        chatSendBtn.disabled = false;
        chatInput.focus();
    }
}

// Render Job Requirements tags
function renderRequirements(reqs) {
    if (!reqs) return;
    
    mustHavesTags.innerHTML = "";
    niceHavesTags.innerHTML = "";
    
    if (reqs.must_have_skills && reqs.must_have_skills.length > 0) {
        reqs.must_have_skills.forEach(skill => {
            const span = document.createElement('span');
            span.className = 'tag must-have-tag';
            span.textContent = skill;
            mustHavesTags.appendChild(span);
        });
    } else {
        mustHavesTags.innerHTML = `<span class="text-muted" style="font-size: 0.8rem;">None extracted</span>`;
    }
    
    if (reqs.nice_to_have_skills && reqs.nice_to_have_skills.length > 0) {
        reqs.nice_to_have_skills.forEach(skill => {
            const span = document.createElement('span');
            span.className = 'tag nice-have-tag';
            span.textContent = skill;
            niceHavesTags.appendChild(span);
        });
    } else {
        niceHavesTags.innerHTML = `<span class="text-muted" style="font-size: 0.8rem;">None extracted</span>`;
    }
    
    reqExperienceBadge.innerHTML = `<i class="fa-solid fa-briefcase"></i> ${reqs.minimum_experience_years || 3}+ Years Required`;
}

// Render Shortlist Candidate Cards
function renderShortlist(candidates) {
    shortlistGrid.innerHTML = "";
    
    if (!candidates || candidates.length === 0) {
        shortlistGrid.innerHTML = `
            <div class="empty-state" style="padding: 2rem;">
                <i class="fa-solid fa-users-slash empty-icon" style="font-size: 2.5rem;"></i>
                <p>No candidates shortlisted for current criteria.</p>
            </div>
        `;
        return;
    }
    
    candidates.forEach((cand, index) => {
        const card = document.createElement('div');
        card.className = 'card candidate-card';
        
        // Status class mapping
        let statusClass = 'no-hire';
        if (cand.recommendation === 'Strong Hire') statusClass = 'strong-hire';
        else if (cand.recommendation === 'Hire') statusClass = 'hire';
        else if (cand.recommendation === 'Borderline / Evaluate Gaps') statusClass = 'borderline';
        
        // Radial ring color mapping
        let progressColor = '#ef4444'; // red
        if (statusClass === 'strong-hire') progressColor = '#10b981'; // green
        else if (statusClass === 'hire') progressColor = '#06b6d4'; // cyan
        else if (statusClass === 'borderline') progressColor = '#f59e0b'; // amber
        
        // Construct Matched/Missing Skills tag HTML
        let mustHaveHTML = "";
        cand.matched_must_have.forEach(s => {
            mustHaveHTML += `<span class="skill-pill matched">${s}</span>`;
        });
        cand.missing_must_have.forEach(s => {
            mustHaveHTML += `<span class="skill-pill missing">${s}</span>`;
        });
        if (cand.matched_must_have.length === 0 && cand.missing_must_have.length === 0) {
            mustHaveHTML = `<span class="text-muted" style="font-size: 0.75rem;">N/A</span>`;
        }
        
        let niceHaveHTML = "";
        cand.matched_nice_to_have.forEach(s => {
            niceHaveHTML += `<span class="skill-pill matched">${s}</span>`;
        });
        cand.missing_nice_to_have.forEach(s => {
            niceHaveHTML += `<span class="skill-pill missing">${s}</span>`;
        });
        if (cand.matched_nice_to_have.length === 0 && cand.missing_nice_to_have.length === 0) {
            niceHaveHTML = `<span class="text-muted" style="font-size: 0.75rem;">N/A</span>`;
        }
        
        // Coaching Tip alert block
        let coachingTipHTML = "";
        if (statusClass === 'borderline' && cand.coaching_tip) {
            coachingTipHTML = `
                <div class="coaching-tip-box">
                    <i class="fa-solid fa-circle-info"></i>
                    <span>${cand.coaching_tip}</span>
                </div>
            `;
        }
        
        card.innerHTML = `
            <div class="rank-badge">Rank #${index + 1}</div>
            
            <!-- Radial scorecard ring -->
            <div class="score-ring-container">
                <svg viewBox="0 0 36 36" class="circular-chart">
                    <path class="circle-bg" d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" />
                    <path class="circle-progress" stroke="${progressColor}" stroke-dasharray="${cand.match_score}, 100" d="M18 2.0845 a 15.9155 15.9155 0 0 1 0 31.831 a 15.9155 15.9155 0 0 1 0 -31.831" />
                    <text x="18" y="20.35" class="circle-score-text">${cand.match_score}</text>
                    <text x="18" y="27" class="circle-score-percent">%</text>
                </svg>
            </div>
            
            <div class="cand-details">
                <div class="cand-meta">
                    <span class="cand-name">${cand.name}</span>
                    <span class="status-badge ${statusClass}">${cand.recommendation}</span>
                </div>
                <div class="cand-contact">
                    <span><i class="fa-solid fa-envelope"></i> ${cand.email}</span>
                    <span><i class="fa-solid fa-phone"></i> ${cand.phone}</span>
                    <span><i class="fa-solid fa-briefcase"></i> ${cand.experience} yrs exp</span>
                </div>
                
                <p class="cand-reasoning">${cand.reasoning}</p>
                
                <div class="cand-skills-summary">
                    <div class="cand-skills-row">
                        <span class="label">Must-Haves:</span>
                        <div class="cand-skills-tags">${mustHaveHTML}</div>
                    </div>
                    <div class="cand-skills-row">
                        <span class="label">Nice-to-Haves:</span>
                        <div class="cand-skills-tags">${niceHaveHTML}</div>
                    </div>
                </div>
                
                ${coachingTipHTML}
                
                <div class="cand-actions">
                    <button class="btn-secondary-sm questions-btn" data-cand-id="${cand.candidate_id}" data-cand-name="${cand.name}">
                        <i class="fa-solid fa-circle-question"></i> View Screening Questions
                    </button>
                </div>
            </div>
        `;
        
        shortlistGrid.appendChild(card);
    });
    
    // Bind modal click events to candidate screening buttons
    document.querySelectorAll('.questions-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const candId = btn.getAttribute('data-cand-id');
            const candName = btn.getAttribute('data-cand-name');
            openScreeningModal(candId, candName);
        });
    });
}

// Render Comparison Matrix Section from Report Markdown
function renderComparisonMatrix(reportMarkdown) {
    if (!reportMarkdown) {
        comparisonMatrixBody.innerHTML = `<p class="text-muted" style="font-size: 0.9rem;">Matrix report missing or loading...</p>`;
        return;
    }
    
    // Extract Comparison Matrix Section from Markdown report
    let matrixMarkdown = "";
    const headerPattern = "## 4. Side-by-Side Candidate Comparison Matrix";
    const startIndex = reportMarkdown.indexOf(headerPattern);
    
    if (startIndex !== -1) {
        // Find next section
        const nextIndex = reportMarkdown.indexOf("## 5.", startIndex + headerPattern.length);
        if (nextIndex !== -1) {
            matrixMarkdown = reportMarkdown.substring(startIndex + headerPattern.length, nextIndex).trim();
        } else {
            matrixMarkdown = reportMarkdown.substring(startIndex + headerPattern.length).trim();
        }
    } else {
        // Fallback: Look for the raw matrix start in case format differs
        const tableStart = reportMarkdown.indexOf("| Candidate ID |");
        if (tableStart !== -1) {
            const nextHeader = reportMarkdown.indexOf("##", tableStart);
            if (nextHeader !== -1) {
                matrixMarkdown = reportMarkdown.substring(tableStart, nextHeader).trim();
            } else {
                matrixMarkdown = reportMarkdown.substring(tableStart).trim();
            }
        } else {
            matrixMarkdown = "Heuristic matrix not compiled inside report markdown.";
        }
    }
    
    comparisonMatrixBody.innerHTML = parseMarkdownToHTML(matrixMarkdown);
}

// Open modal and fetch tailored questions
async function openScreeningModal(candidateId, candidateName) {
    modalCandidateName.textContent = `Screening Interview Questions: ${candidateName}`;
    modalCandidateBody.innerHTML = `
        <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 2rem;">
            <span class="loader" style="width: 28px; height: 28px; color: var(--color-primary); margin-bottom: 0.75rem;"></span>
            <p class="text-secondary" style="font-size: 0.9rem;">Generating tailored screening questions based on resume gaps...</p>
        </div>
    `;
    candidateModal.classList.remove('hidden');
    
    try {
        const response = await fetch(`/api/sourcing/questions?candidate_id=${encodeURIComponent(candidateId)}&thread_id=${currentThreadId}`);
        if (!response.ok) {
            const errData = await response.json();
            throw new Error(errData.detail || "Questions fetch error");
        }
        
        const data = await response.json();
        
        let questionsHTML = `
            <h4><i class="fa-solid fa-list-ol"></i> Tailored Technical Questions</h4>
            <div class="modal-question-list">
        `;
        
        if (data.questions && data.questions.length > 0) {
            data.questions.forEach((q, index) => {
                // Remove numbers or list symbols prefix if LLM generates it
                const cleanedQ = q.replace(/^[-\d.\s]+/g, '');
                questionsHTML += `
                    <div class="modal-question-item">
                        <span class="num">Question #${index + 1}</span>
                        <p>${cleanedQ}</p>
                    </div>
                `;
            });
        } else {
            questionsHTML += `<p class="text-muted">No screening questions available.</p>`;
        }
        questionsHTML += `</div>`;
        
        modalCandidateBody.innerHTML = questionsHTML;
        
    } catch (err) {
        console.error(err);
        modalCandidateBody.innerHTML = `
            <div class="coaching-tip-box" style="margin-top: 0; background: rgba(239, 68, 68, 0.05); border: 1px solid rgba(239, 68, 68, 0.15); border-left: 3px solid var(--status-rejected);">
                <i class="fa-solid fa-circle-exclamation" style="color: var(--status-rejected);"></i>
                <span style="color: var(--status-rejected);">Failed to load interview questions: ${err.message}</span>
            </div>
        `;
    }
}

// Close Screening Modal
function closeModal() {
    candidateModal.classList.add('hidden');
}

// Toggle loading state on main buttons
function setButtonLoading(isLoading) {
    if (isLoading) {
        btnText.classList.add('hidden');
        btnLoader.classList.remove('hidden');
        sourceBtn.disabled = true;
    } else {
        btnText.classList.remove('hidden');
        btnLoader.classList.add('hidden');
        sourceBtn.disabled = false;
    }
}

// Append messages to Chat window
function appendChatMessage(sender, text) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${sender}-message`;
    
    if (sender === 'user') {
        msgDiv.textContent = text;
    } else {
        // Server message / Agent message can contain HTML structure
        msgDiv.innerHTML = text;
    }
    
    chatMessages.appendChild(msgDiv);
    
    // Auto-scroll chat to bottom
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Simple local Markdown parser to convert lists, bold text, headers, and tables to beautiful HTML
function parseMarkdownToHTML(markdown) {
    if (!markdown) return "";
    
    let html = markdown.trim();
    
    // Parse tables
    const lines = html.split('\n');
    let inTable = false;
    let tableHTML = "";
    let formattedLines = [];
    
    for (let i = 0; i < lines.length; i++) {
        const line = lines[i].trim();
        
        if (line.startsWith('|') && line.endsWith('|')) {
            // Ignore formatting dividers e.g. | :--- | :--- |
            if (line.includes('---')) {
                continue;
            }
            
            const cells = line.split('|').slice(1, -1).map(c => c.trim());
            
            if (!inTable) {
                inTable = true;
                tableHTML = "<table><thead><tr>";
                cells.forEach(c => {
                    tableHTML += `<th>${c}</th>`;
                });
                tableHTML += "</tr></thead><tbody>";
            } else {
                tableHTML += "<tr>";
                cells.forEach(c => {
                    // Simple inline bold formatting inside cells
                    const bolded = c.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
                    tableHTML += `<td>${bolded}</td>`;
                });
                tableHTML += "</tr>";
            }
        } else {
            if (inTable) {
                inTable = false;
                tableHTML += "</tbody></table>";
                formattedLines.push(tableHTML);
                tableHTML = "";
            }
            formattedLines.push(lines[i]);
        }
    }
    
    if (inTable) {
        tableHTML += "</tbody></table>";
        formattedLines.push(tableHTML);
    }
    
    html = formattedLines.join('\n');
    
    // Convert Headers (h3, h4)
    html = html.replace(/^### (.*?)$/gm, '<h3>$1</h3>');
    html = html.replace(/^#### (.*?)$/gm, '<h4>$1</h4>');
    
    // Convert Bold text **bold**
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    
    // Convert Bullet Lists
    // Matches lines starting with - or * and converts them
    let inList = false;
    const bulletLines = html.split('\n');
    let bulletFormatted = [];
    
    for (let i = 0; i < bulletLines.length; i++) {
        let line = bulletLines[i];
        const match = line.match(/^[-*]\s+(.*?)$/);
        
        if (match) {
            if (!inList) {
                inList = true;
                bulletFormatted.push("<ul>");
            }
            bulletFormatted.push(`<li>${match[1]}</li>`);
        } else {
            if (inList) {
                inList = false;
                bulletFormatted.push("</ul>");
            }
            bulletFormatted.push(line);
        }
    }
    if (inList) {
        bulletFormatted.push("</ul>");
    }
    html = bulletFormatted.join('\n');
    
    // Convert newlines (excluding inside lists or tables) to <br> or wrap in <p>
    // To make it simple, we replace sequential newlines with double line-breaks
    html = html.replace(/\n\n/g, '<br><br>');
    
    return html;
}

// Run init on DOM Content Loaded
document.addEventListener('DOMContentLoaded', init);
