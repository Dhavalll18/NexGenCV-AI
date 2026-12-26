"""
ATS Scorer Service - Calculates ATS compatibility score and provides insights
"""
import re
from typing import Dict, List, Any
from app.models.schemas import (
    SkillsData, DomainInfo, ScoreBreakdown, 
    ATSIssue, Suggestion, KeywordsAnalysis
)


class ATSScorer:
    """Calculate ATS score and provide improvement suggestions"""
    
    # Important keywords by domain
    DOMAIN_KEYWORDS = {
        'Software / IT': [
            'developed', 'built', 'implemented', 'designed', 'architected',
            'optimized', 'deployed', 'integrated', 'automated', 'tested',
            'scalable', 'performance', 'api', 'database', 'cloud', 'agile'
        ],
        'Data / AI': [
            'analyzed', 'modeled', 'predicted', 'visualized', 'processed',
            'accuracy', 'precision', 'recall', 'f1', 'auc', 'training',
            'dataset', 'feature', 'pipeline', 'insight', 'recommendation'
        ],
        'Marketing': [
            'campaign', 'engagement', 'conversion', 'roi', 'reach',
            'impression', 'click-through', 'brand', 'content', 'strategy',
            'audience', 'growth', 'optimization', 'analytics', 'social'
        ],
        'Finance': [
            'analyzed', 'forecasted', 'modeled', 'valued', 'audited',
            'budgeted', 'reported', 'compliance', 'risk', 'revenue',
            'cost reduction', 'profit', 'investment', 'portfolio', 'reconciled'
        ],
        'General': [
            'managed', 'led', 'achieved', 'improved', 'increased',
            'reduced', 'delivered', 'collaborated', 'created', 'developed',
            'implemented', 'designed', 'analyzed', 'optimized', 'trained'
        ]
    }
    
    # Required sections for a complete resume
    REQUIRED_SECTIONS = [
        'experience', 'education', 'skills'
    ]
    
    # Certifications, where relevant, are an alternative to projects rather than
    # a compulsory credential. Never encourage inventing qualifications.
    RECOMMENDED_SECTIONS = ['summary', 'projects', 'certifications']
    
    @staticmethod
    def _has_keyword(text: str, keyword: str) -> bool:
        """Match complete words/phrases, not substrings like 'api' in 'capital'."""
        return bool(re.search(r"(?<!\w)" + re.escape(keyword.casefold()) + r"(?!\w)", text.casefold()))

    def calculate_score(
        self, 
        parsed_data: Dict, 
        skills: SkillsData, 
        domain: DomainInfo,
        parsing_method: str = "standard",
        ocr_confidence: str = None
    ) -> Dict[str, Any]:
        """Calculate comprehensive ATS score
        
        Args:
            parsed_data: Parsed resume data
            skills: Extracted skills
            domain: Classified domain
            parsing_method: "standard" | "ocr" | "ocr_unavailable"
            ocr_confidence: "low" | "medium" | "high" (only when OCR used)
        """
        
        # OCR adjustment factors (reduce strictness for OCR text)
        is_ocr = parsing_method == "ocr"
        ocr_penalty_reduction = 0.7 if is_ocr else 1.0  # Reduce penalties by 30% for OCR
        
        raw_text = parsed_data.get('raw_text', '')
        sections = parsed_data.get('sections', {})
        formatting = parsed_data.get('formatting', {})
        candidate = parsed_data.get('candidate', {})
        experience = parsed_data.get('experience', {})
        projects = parsed_data.get('projects', [])
        
        # Calculate individual scores
        keyword_score = self._calculate_keyword_score(raw_text, domain.primary)
        section_score = self._calculate_section_score(sections, candidate)
        formatting_score = self._calculate_formatting_score(
            formatting, raw_text, is_ocr=is_ocr, penalty_factor=ocr_penalty_reduction
        )
        skill_score = self._calculate_skill_score(skills)
        experience_score = self._calculate_experience_score(experience)
        project_score = self._calculate_project_score(projects)
        
        # Create breakdown
        breakdown = ScoreBreakdown(
            keyword_relevance=keyword_score,
            section_completeness=section_score,
            formatting_score=formatting_score,
            skill_relevance=skill_score,
            experience_clarity=experience_score,
            project_impact=project_score
        )
        
        # Calculate weighted final score
        weights = {
            'keyword_relevance': 0.20,
            'section_completeness': 0.20,
            'formatting_score': 0.15,
            'skill_relevance': 0.20,
            'experience_clarity': 0.15,
            'project_impact': 0.10
        }
        
        final_score = int(
            keyword_score * weights['keyword_relevance'] +
            section_score * weights['section_completeness'] +
            formatting_score * weights['formatting_score'] +
            skill_score * weights['skill_relevance'] +
            experience_score * weights['experience_clarity'] +
            project_score * weights['project_impact']
        )
        
        
        # Determine category
        category = self._get_score_category(final_score)
        
        # Identify issues
        issues = self._identify_issues(
            raw_text, sections, formatting, 
            skills, candidate, experience
        )
        
        # Add OCR notice if applicable
        if is_ocr:
            ocr_notice = ATSIssue(
                type='parsing',
                severity='Low',
                description=f'Resume was processed using OCR (scanned document detected). Confidence: {ocr_confidence or "unknown"}.',
                suggestion='For best results, upload a text-based PDF or DOCX file rather than a scanned document.'
            )
            issues.insert(0, ocr_notice)
        
        # Generate suggestions
        suggestions = self._generate_suggestions(
            raw_text, domain.primary, skills, 
            sections, experience, projects
        )
        
        # Keywords analysis
        keywords_analysis = self._analyze_keywords(raw_text, domain.primary)
        
        # Enrich experience summary with card-display fields
        experience_data = parsed_data.get('experience')
        if experience_data and hasattr(experience_data, 'positions'):
            positions = experience_data.positions
            experience_data.total_roles = len(positions)
            experience_data.action_verb_count = sum(p.action_verbs_count for p in positions)
            experience_data.metrics_count = sum(1 for p in positions if p.has_metrics)
            experience_data.summary = f"{len(positions)} position{'s' if len(positions) != 1 else ''} detected with {experience_data.action_verb_count} action verb usage."

        # Enrich skills with missing_skills for frontend gap display
        missing_skill_names = self._get_missing_skills(skills, domain.primary)
        from app.models.schemas import MissingSkill
        skills.missing_skills = [MissingSkill(name=s, category="Recommended", priority="High") for s in missing_skill_names]

        return {
            'score': final_score,
            'breakdown': breakdown,
            'category': category,
            'issues': issues,
            'suggestions': suggestions,
            'keywords_analysis': keywords_analysis
        }
    
    def _calculate_keyword_score(self, text: str, domain: str) -> int:
        """Score based on keyword presence and relevance"""
        text_lower = text.lower()
        keywords = self.DOMAIN_KEYWORDS.get(domain, self.DOMAIN_KEYWORDS['General'])
        
        found = sum(1 for kw in keywords if self._has_keyword(text_lower, kw))
        
        # Also check for general action verbs
        action_verbs = [
            'achieved', 'analyzed', 'architected', 'automated', 'built',
            'collaborated', 'created', 'delivered', 'deployed', 'designed',
            'developed', 'enhanced', 'evaluated', 'generated', 'implemented',
            'improved', 'integrated', 'launched', 'managed', 'optimized',
            'reduced', 'resolved', 'tested', 'validated'
        ]
        verb_count = sum(1 for v in action_verbs if self._has_keyword(text_lower, v))
        
        keyword_ratio = found / len(keywords)
        verb_ratio = min(1.0, verb_count / 5)
        
        score = int((keyword_ratio * 60) + (verb_ratio * 40))
        return min(100, score)
    
    def _calculate_section_score(self, sections: Dict, candidate: Any) -> int:
        """Score based on section completeness"""
        score = 0
        
        # Required sections (60 points)
        for section in self.REQUIRED_SECTIONS:
            if section in sections and len(sections[section].strip()) > 12:
                score += 20
        
        # Contact info (20 points)
        candidate_dict = candidate.dict() if hasattr(candidate, 'dict') else candidate
        if candidate_dict.get('email'):
            score += 10
        if candidate_dict.get('phone'):
            score += 10
        
        # Summary and supporting evidence (20 points). Certifications are
        # optional; a relevant project section can satisfy the evidence criterion.
        if len(sections.get('summary', '').strip()) > 20:
            score += 10
        if any(len(sections.get(section, '').strip()) > 20
               for section in ('projects', 'certifications')):
            score += 10
        
        return min(100, score)
    
    def _calculate_formatting_score(
        self, 
        formatting: Dict, 
        text: str,
        is_ocr: bool = False,
        penalty_factor: float = 1.0
    ) -> int:
        """Score based on formatting quality
        
        Args:
            formatting: Formatting metadata
            text: Raw resume text
            is_ocr: Whether text was extracted via OCR
            penalty_factor: Multiplier for penalties (reduced for OCR)
        """
        score = 100
        
        # Penalize for tables (reduced for OCR since detection may be inaccurate)
        if formatting.get('has_tables'):
            score -= int(15 * penalty_factor)
        
        # Penalize for images (reduced for OCR)
        if formatting.get('has_images'):
            score -= int(10 * penalty_factor)
        
        # Check word count (too short or too long)
        # More lenient for OCR since extraction may miss some text
        word_count = formatting.get('word_count', len(text.split()))
        min_words = 150 if is_ocr else 200
        if word_count < min_words:
            score -= int(20 * penalty_factor)
        elif word_count > 1500:
            score -= int(10 * penalty_factor)
        
        # Check for good structure (bullet points)
        # More lenient for OCR since bullet detection may fail
        bullet_count = text.count('•') + text.count('●') + text.count('-')
        min_bullets = 3 if is_ocr else 5
        if bullet_count < min_bullets:
            score -= int(10 * penalty_factor)
        elif bullet_count > 50:
            score -= int(5 * penalty_factor)
        
        # Check for special characters that might cause issues
        # Skip this check for OCR since it introduces artifacts
        if not is_ocr:
            special_chars = ['→', '★', '☆', '✓', '✔', '✗', '❖', '◆']
            for char in special_chars:
                if char in text:
                    score -= 3
        
        return max(0, min(100, score))
    
    def _calculate_skill_score(self, skills: SkillsData) -> int:
        """Score based on skills quality"""
        score = 0
        
        # Base score on skill count
        if skills.total_count >= 15:
            score += 40
        elif skills.total_count >= 10:
            score += 30
        elif skills.total_count >= 5:
            score += 20
        elif skills.total_count > 0:
            score += 10
        
        # Bonus for technical skills
        if skills.programming_languages:
            score += 15
        if skills.frameworks:
            score += 15
        if skills.tools:
            score += 10
        if skills.databases:
            score += 10
        
        # Bonus for soft skills
        if skills.soft_skills:
            score += 10
        
        return min(100, score)
    
    def _calculate_experience_score(self, experience: Any) -> int:
        """Score based on experience quality"""
        if not experience:
            return 30
        
        exp_dict = experience.dict() if hasattr(experience, 'dict') else experience
        positions = exp_dict.get('positions', [])
        
        if not positions:
            return 30
        
        score = 30  # Base score
        
        # Score for number of positions
        if len(positions) >= 3:
            score += 20
        elif len(positions) >= 2:
            score += 15
        else:
            score += 10
        
        # Score for bullet quality
        avg_quality = exp_dict.get('overall_quality', 0)
        score += int(avg_quality * 0.5)
        
        return min(100, score)
    
    def _calculate_project_score(self, projects: List) -> int:
        """Score based on projects quality"""
        if not projects:
            return 40  # No projects is not terrible
        
        # Average the quality of distinct projects, not the count. One strong
        # project can score as highly as several; duplicate titles confer no bonus.
        quality = {}
        for project in projects:
            item = project.dict() if hasattr(project, 'dict') else project
            title = str(item.get('title') or '').strip().casefold()
            if not title or title in quality:
                continue
            quality[title] = max(0, min(100, float(item.get('score', 0) or 0)))
        return round(sum(quality.values()) / len(quality)) if quality else 40

    def _get_score_category(self, score: int) -> str:
        """Get score category label"""
        if score >= 80:
            return 'Excellent'
        elif score >= 60:
            return 'Good'
        elif score >= 40:
            return 'Needs Improvement'
        else:
            return 'Poor'
    
    def _identify_issues(
        self, text: str, sections: Dict, formatting: Dict,
        skills: SkillsData, candidate: Any, experience: Any
    ) -> List[ATSIssue]:
        """Identify ATS compatibility issues"""
        issues = []
        
        def make_issue(i_type: str, sev: str, desc: str, sug: str) -> ATSIssue:
            return ATSIssue(
                type=i_type,
                category=i_type.title(),
                severity=sev,
                description=desc,
                message=desc,
                suggestion=sug
            )

        # Formatting issues
        if formatting.get('has_tables'):
            issues.append(make_issue(
                'formatting', 'High',
                'Tables detected in resume',
                'Replace tables with simple bullet points. ATS systems often cannot parse table content correctly.'
            ))
        
        if formatting.get('has_images'):
            issues.append(make_issue(
                'formatting', 'Medium',
                'Images or graphics detected',
                'Remove images, logos, and icons. Use text-only formatting for better ATS compatibility.'
            ))
        
        # Contact info issues
        candidate_dict = candidate.dict() if hasattr(candidate, 'dict') else candidate
        if not candidate_dict.get('email'):
            issues.append(make_issue(
                'contact', 'High',
                'Email address not detected',
                'Add a clearly formatted email address at the top of your resume.'
            ))
        
        if not candidate_dict.get('phone'):
            issues.append(make_issue(
                'contact', 'Medium',
                'Phone number not detected',
                'Add a phone number in standard format (e.g., (555) 123-4567).'
            ))
        
        # Section issues
        if 'experience' not in sections:
            issues.append(make_issue(
                'section', 'High',
                'Work Experience section not detected',
                'Add a clearly labeled "Experience" or "Work Experience" section header.'
            ))
        
        if 'education' not in sections:
            issues.append(make_issue(
                'section', 'Medium',
                'Education section not detected',
                'Add a clearly labeled "Education" section header.'
            ))
        
        if 'skills' not in sections:
            issues.append(make_issue(
                'section', 'Medium',
                'Skills section not detected',
                'Add a dedicated "Skills" section to highlight your technical and soft skills.'
            ))
        
        # Skills issues
        if skills.total_count < 5:
            issues.append(make_issue(
                'skills', 'Medium',
                'Limited skills detected',
                'Add more relevant skills. Include programming languages, tools, and soft skills.'
            ))
        
        # Content issues
        text_lower = text.lower()
        word_count = len(text.split())
        
        if word_count < 200:
            issues.append(make_issue(
                'content', 'High',
                'Resume appears too short',
                'Add more detail about your experience, projects, and achievements.'
            ))
        
        # Check for generic descriptions
        generic_phrases = [
            'responsible for', 'duties included', 'helped with',
            'worked on', 'assisted in'
        ]
        generic_count = sum(1 for p in generic_phrases if p in text_lower)
        if generic_count >= 3:
            issues.append(make_issue(
                'content', 'Medium',
                'Generic job descriptions detected',
                'Replace generic phrases like "responsible for" with action verbs like "developed", "led", or "implemented".'
            ))
        
        # Check for metrics
        has_metrics = bool(re.search(r'\d+%|\$[\d,]+|\d+\s*(users|customers|clients|employees|projects)', text))
        if not has_metrics:
            issues.append(make_issue(
                'content', 'Medium',
                'No quantifiable achievements detected',
                'Add metrics and numbers to demonstrate impact (e.g., "Increased sales by 25%", "Managed team of 5").'
            ))
        
        return issues
    
    def _generate_suggestions(
        self, text: str, domain: str, skills: SkillsData,
        sections: Dict, experience: Any, projects: List
    ) -> List[Suggestion]:
        """Generate improvement suggestions"""
        suggestions = []
        text_lower = text.lower()
        
        # Skill suggestions
        missing_skills = self._get_missing_skills(skills, domain)
        if missing_skills:
            suggestions.append(Suggestion(
                category='Skills',
                title='Add in-demand skills',
                description=f'Consider these common {domain} skills only if relevant to the job description and supported by your actual experience:',
                priority='High',
                examples=missing_skills[:5]
            ))
        
        # Action verb suggestions
        weak_verbs = ['helped', 'worked', 'assisted', 'was responsible']
        strong_verbs = ['developed', 'implemented', 'architected', 'delivered', 'optimized']
        
        has_weak_verbs = any(v in text_lower for v in weak_verbs)
        if has_weak_verbs:
            suggestions.append(Suggestion(
                category='Content',
                title='Use stronger action verbs',
                description='Replace weak verbs with powerful action verbs to make your achievements stand out.',
                priority='High',
                examples=[f'Instead of "helped develop", use "developed"',
                         f'Instead of "worked on", use "led" or "implemented"',
                         f'Instead of "was responsible for", use "managed" or "oversaw"']
            ))
        
        # Quantification suggestions
        if not re.search(r'\d+%', text):
            suggestions.append(Suggestion(
                category='Impact',
                title='Add quantifiable achievements',
                description='Include specific metrics and numbers to demonstrate your impact.',
                priority='High',
                examples=['Increased efficiency by 40%',
                         'Reduced costs by $50,000 annually',
                         'Managed team of 8 engineers',
                         'Delivered 15 projects on time']
            ))
        
        # Section suggestions
        if 'summary' not in sections:
            suggestions.append(Suggestion(
                category='Structure',
                title='Add a professional summary',
                description='A 2-3 sentence summary at the top helps recruiters quickly understand your value proposition.',
                priority='Medium',
                examples=[f'Results-driven {domain} professional with X years of experience...']
            ))
        
        # Project suggestions
        if not projects:
            suggestions.append(Suggestion(
                category='Projects',
                title='Highlight relevant work if applicable',
                description='A project or work sample can demonstrate practical skills. One well-described project is sufficient.',
                priority='Medium',
                examples=['Include project name, technologies used, and truthful measurable scope or outcomes']
            ))
        elif self._calculate_project_score(projects) < 80:
            suggestions.append(Suggestion(
                category='Projects',
                title='Strengthen project evidence',
                description='Describe your actual contribution, implementation details and measurable scope or outcomes instead of adding projects for quantity.',
                priority='Medium',
                examples=['Name the technologies, explain what you built, and include a substantiated result when available']
            ))
        
        # Keywords suggestions
        domain_keywords = self.DOMAIN_KEYWORDS.get(domain, self.DOMAIN_KEYWORDS['General'])
        missing_keywords = [kw for kw in domain_keywords if not self._has_keyword(text_lower, kw)][:5]
        if missing_keywords:
            suggestions.append(Suggestion(
                category='Keywords',
                title='Add industry keywords',
                description=f'These are broad {domain} keywords, not required qualifications. Add them only when relevant to the target role and supported by your experience:',
                priority='Medium',
                examples=missing_keywords
            ))
        
        return suggestions
    
    def _get_missing_skills(self, skills: SkillsData, domain: str) -> List[str]:
        """Get skills that are commonly required but missing"""
        domain_skills = {
            'Software / IT': ['Python', 'JavaScript', 'React', 'AWS', 'Docker', 'Git', 'SQL', 'REST API'],
            'Data / AI': ['Python', 'SQL', 'TensorFlow', 'Pandas', 'Machine Learning', 'Statistics', 'Tableau'],
            'Marketing': ['Google Analytics', 'SEO', 'Content Strategy', 'HubSpot', 'Social Media Marketing'],
            'Finance': ['Excel', 'Financial Modeling', 'SQL', 'Power BI', 'Risk Analysis'],
            'Design': ['Figma', 'Adobe XD', 'User Research', 'Prototyping', 'Design Systems'],
            'HR': ['Workday', 'ATS', 'Recruiting', 'Employee Relations', 'HRIS'],
            'Sales': ['Salesforce', 'CRM', 'Pipeline Management', 'Negotiation', 'Cold Calling']
        }
        
        required = domain_skills.get(domain, domain_skills['Software / IT'])
        current = set(
            s.lower() for s in 
            skills.programming_languages + skills.frameworks + 
            skills.tools + skills.databases + skills.soft_skills
        )
        
        missing = [s for s in required if s.lower() not in current]
        return missing
    
    def _analyze_keywords(self, text: str, domain: str) -> KeywordsAnalysis:
        """Analyze keyword density and populate all alias fields for frontend compatibility."""
        text_lower = text.lower()
        domain_keywords = self.DOMAIN_KEYWORDS.get(domain, self.DOMAIN_KEYWORDS['General'])

        found = [kw for kw in domain_keywords if self._has_keyword(text_lower, kw)]
        missing = [kw for kw in domain_keywords if not self._has_keyword(text_lower, kw)]
        general_keywords = self.DOMAIN_KEYWORDS['General']
        recommended = [kw for kw in general_keywords if not self._has_keyword(text_lower, kw) and kw not in found]
        match_pct = int((len(found) / max(len(domain_keywords), 1)) * 100)

        return KeywordsAnalysis(
            found=found,
            found_keywords=found,          # alias for frontend
            missing=missing[:10],
            missing_keywords=missing[:10],  # alias for frontend
            match_percentage=match_pct,
            recommended=recommended[:5]
        )
