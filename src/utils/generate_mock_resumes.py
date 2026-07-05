import os

def generate_mock_resumes():
    resumes_dir = "data/resumes"
    os.makedirs(resumes_dir, exist_ok=True)
    
    candidates = {
        "candidate_001.txt": """Charlie Miller
Email: charlie.miller@email.com
Phone: 650-555-0187
Professional Summary: Reliable DevOps and Site Reliability Engineer with 4 years of experience orchestrating large-scale cloud infrastructures on AWS and GCP. Specialized in container orchestration via Kubernetes, Infrastructure as Code (Terraform), and automated continuous delivery.
Technical Skills: AWS, Kubernetes, Terraform, Docker, Python, Bash, Go, CI/CD
Experience: Cloud Infrastructure Engineer | CloudScale | 2022 - Present
* Managed production Kubernetes clusters (EKS) hosting 100+ containerized microservices.
""",

        "candidate_002.txt": """Bob Chen
Email: bob.chen@email.com
Phone: 510-555-0143
Professional Summary: Backend Software Engineer with 8 years of experience specializing in server-side logic, API design, and database management. Deep expertise in Python, Django, Flask, Node.js, and PostgreSQL. Experienced in scaling microservices and implementing Dockerized containers.
Technical Skills: Python, Django, Flask, FastAPI, Node.js, PostgreSQL, MongoDB, Redis, Docker, Git, Nginx, CI/CD pipelines, JavaScript
Experience: Senior Backend Engineer | ServerCraft | 2021 - Present
* Architected a real-time messaging pipeline using Python, Node.js, Django channels, and Redis.
""",

        "candidate_003.txt": """Alex Rivera
Email: alex.rivera@email.com
Phone: 415-555-0192
Professional Summary: Senior Frontend Engineer with 6 years of experience designing, building, and maintaining responsive web applications. Expert in React, TypeScript, and modern state management libraries. Passionate about page optimization, accessibility, and clean CSS interfaces.
Technical Skills: JavaScript, TypeScript, HTML5, CSS3, React, Redux, Next.js, Express, TailwindCSS, Docker, Git, GraphQL
Experience: Frontend Tech Lead | WebApps Inc | 2022 - Present
* Led a team of 4 developers to build a high-performance analytics dashboard using React, TypeScript, and Redux.
""",

        "candidate_004.txt": """Diana Prince
Email: diana.prince@email.com
Phone: 202-555-0111
Professional Summary: Junior React Developer with 2 years of experience. Focus on HTML, CSS, JavaScript, and building clean web interfaces.
Technical Skills: JavaScript, React, HTML5, CSS3, Git
Experience: Associate Developer | TechStart | 2024 - Present
* Built React UI widgets and integrated simple REST API endpoints.
""",

        "candidate_005.txt": """Evan Wright
Email: evan.wright@email.com
Phone: 206-555-0122
Professional Summary: Senior Python Developer with 7 years of experience. Experienced in microservice architecture, FastAPI, and PostgreSQL.
Technical Skills: Python, FastAPI, Django, PostgreSQL, Docker, Git, CI/CD
Experience: Senior Backend Developer | DataFlow | 2020 - Present
* Designed scalable data pipelines and RESTful APIs using FastAPI and PostgreSQL.
""",

        "candidate_006.txt": """Fiona Gallagher
Email: fiona.g@email.com
Phone: 312-555-0133
Professional Summary: DevOps Engineer with 3 years of experience. Specializing in Docker, AWS services, and shell scripting.
Technical Skills: AWS, Docker, Git, Bash, Python, Linux
Experience: Systems Engineer | NetDeploy | 2023 - Present
* Configured automated deployment pipelines and managed cloud resources on AWS.
""",

        "candidate_007.txt": """George Costanza
Email: george.c@email.com
Phone: 212-555-0144
Professional Summary: Frontend Developer with 4 years of experience focusing on Vue.js, TailwindCSS, and JavaScript.
Technical Skills: JavaScript, Vue, TailwindCSS, HTML5, CSS3, Git
Experience: Frontend UI Developer | Vandelay Industries | 2022 - Present
* Designed responsive user interfaces using Vue and Tailwind CSS.
""",

        "candidate_008.txt": """Hannah Abbott
Email: hannah.a@email.com
Phone: 518-555-0155
Professional Summary: Full Stack Software Engineer with 5 years of experience. Fluent in TypeScript, Node.js, Express, and React.
Technical Skills: JavaScript, TypeScript, React, Node.js, Express, MongoDB, Git
Experience: Full Stack Engineer | AppWorks | 2021 - Present
* Constructed end-to-end features using TypeScript, React frontends, and Node.js backends.
""",

        "candidate_009.txt": """Ian Malcolm
Email: ian.m@email.com
Phone: 512-555-0166
Professional Summary: Data Infrastructure Architect with 9 years of experience. Specializes in SQL, MongoDB, and Python scaling.
Technical Skills: Python, SQL, PostgreSQL, MongoDB, Redis, Docker
Experience: Database Architect | DinoData | 2017 - Present
* Maintained large database clusters and optimized search indexing latency.
""",

        "candidate_010.txt": """Julia Roberts
Email: julia.r@email.com
Phone: 310-555-0177
Professional Summary: Android Developer with 4 years of experience in Java, Kotlin, and Gradle setups.
Technical Skills: Java, Kotlin, Android SDK, Git
Experience: Mobile Engineer | PhoneApps | 2022 - Present
* Built custom Android apps and published to Google Play Store.
""",

        "candidate_011.txt": """Kevin Malone
Email: kevin.m@email.com
Phone: 570-555-0188
Professional Summary: Junior Backend Developer with 1 year of experience in Python and Flask.
Technical Skills: Python, Flask, SQL, Git
Experience: Junior Backend Developer | DunderMifflin | 2025 - Present
* Created simple backend server configurations and database schemas.
""",

        "candidate_012.txt": """Laura Palmer
Email: laura.p@email.com
Phone: 206-555-0199
Professional Summary: Cloud SRE with 5 years of experience. Expert in Kubernetes, AWS, Terraform, and site reliability.
Technical Skills: AWS, Kubernetes, Docker, Terraform, Bash, Linux, CI/CD
Experience: Site Reliability Engineer | TwinPeaks Cloud | 2021 - Present
* Configured automated monitoring alerting and managed multi-tenant EKS clusters.
""",

        "candidate_013.txt": """Michael Scott
Email: regionalmanager@email.com
Phone: 570-555-0211
Professional Summary: Frontend UI developer with 3 years of experience in Angular and TypeScript.
Technical Skills: JavaScript, TypeScript, Angular, HTML5, CSS3, Git
Experience: UI Developer | PaperUI | 2023 - Present
* Built business dashboards using Angular and custom styles.
""",

        "candidate_014.txt": """Nancy Drew
Email: nancy.d@email.com
Phone: 845-555-0222
Professional Summary: Cyber Security Analyst and Scripting expert with 4 years of experience.
Technical Skills: Python, Bash, Linux, Wireshark, SQL
Experience: Security Specialist | DetectIT | 2022 - Present
* Automated system audit checks using Python scripting.
""",

        "candidate_015.txt": """Oscar Martinez
Email: oscar.m@email.com
Phone: 570-555-0233
Professional Summary: Database Administrator with 6 years of experience. Master of SQL, PostgreSQL, and data integrity.
Technical Skills: SQL, PostgreSQL, MongoDB, Linux, Bash
Experience: Lead DBA | Scranton Accounts | 2020 - Present
* Designed failover database strategies and optimized transaction processing.
""",

        "candidate_016.txt": """Peter Parker
Email: peter.p@email.com
Phone: 718-555-0244
Professional Summary: Senior Frontend React Developer with 8 years of experience. Expert in JavaScript, Redux, and React.
Technical Skills: JavaScript, React, Redux, Webpack, Git, HTML5, CSS3
Experience: Tech Lead | DailyBugle Tech | 2018 - Present
* Developed state-management modules in Redux supporting large media feeds.
""",

        "candidate_017.txt": """Quinn Fabray
Email: quinn.f@email.com
Phone: 419-555-0255
Professional Summary: Java Enterprise Developer with 5 years of experience. Expert in Spring Boot and PostgreSQL.
Technical Skills: Java, Spring Boot, SQL, PostgreSQL, Git
Experience: Software Engineer | EnterpriseJava | 2021 - Present
* Built enterprise microservices in Spring Boot for financial clients.
""",

        "candidate_018.txt": """Ryan Howard
Email: temp@email.com
Phone: 570-555-0266
Professional Summary: Junior Full Stack Developer with 2 years of experience in React and Node.js.
Technical Skills: JavaScript, React, Node.js, Express, MongoDB, Git
Experience: Full Stack Engineer | WUPHF | 2024 - Present
* Developed social media prototypes in React and Node.
""",

        "candidate_019.txt": """Sherlock Holmes
Email: sherlock.h@email.com
Phone: 44-20-555-0277
Professional Summary: Systems Architect with 10 years of experience. Deep understanding of C++, Go, and Linux systems.
Technical Skills: C++, Go, Python, Linux, Bash, Git
Experience: Principal Systems Architect | BakerStreet Tech | 2016 - Present
* Designed distributed systems and database engines in Go and C++.
""",

        "candidate_020.txt": """Tony Stark
Email: tony@stark.com
Phone: 310-555-0288
Professional Summary: Lead SRE and Infrastructure Architect with 12 years of experience. Expert in AWS, Kubernetes, Docker, Terraform, and Go.
Technical Skills: AWS, Kubernetes, Docker, Terraform, Go, Python, Git, CI/CD, Bash
Experience: Chief SRE | Stark Industries | 2014 - Present
* Orchestrated automated, global container infrastructures hosting microservices.
"""
    }
    
    for filename, content in candidates.items():
        file_path = os.path.join(resumes_dir, filename)
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content.strip())
            
    print(f"Programmatically generated {len(candidates)} mock resumes in {resumes_dir}/.")

if __name__ == "__main__":
    generate_mock_resumes()
