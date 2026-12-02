// CI for the Pathway application. Runs on every push to main and on every PR
// (the Pathway-Application-CI multibranch job discovers both). Tests never
// reach Supabase, Plaid or email: tests/conftest.py fakes them, so no secrets
// are needed here.
pipeline {
    agent any

    options {
        timeout(time: 20, unit: 'MINUTES')
        timestamps()
        buildDiscarder(logRotator(numToKeepStr: '30'))
    }

    environment {
        VENV_DIR = 'venv'
        PYTEST = 'pytest -v --tb=short -p no:cacheprovider'
    }

    stages {
        stage('Setup') {
            steps {
                echo 'Setting up Python environment...'
                // reportlab 5 needs Python 3.10+, and macOS's own python3 is
                // 3.9. Jenkins runs under launchd, whose PATH may not include
                // Homebrew, so look there explicitly.
                sh '''
                    PY=""
                    for c in python3.12 python3.11 /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.11 python3; do
                        if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 10))'; then
                            PY="$c"; break
                        fi
                    done
                    [ -n "$PY" ] || { echo "No Python 3.10+ found on this agent"; exit 1; }
                    echo "Using $PY ($("$PY" --version))"
                    rm -rf ${VENV_DIR}
                    "$PY" -m venv ${VENV_DIR}
                    . ${VENV_DIR}/bin/activate
                    pip install --quiet --upgrade pip
                    pip install --quiet -r requirements.txt -r requirements-dev.txt
                '''
            }
        }

        stage('App Imports') {
            steps {
                echo 'Checking app.py compiles and imports...'
                sh '''
                    . ${VENV_DIR}/bin/activate
                    python -m py_compile app.py
                '''
            }
        }

        stage('Form Validation Tests') {
            steps {
                echo 'Required fields, EIN/SSN/phone/ZIP/FICO formats, second owner...'
                sh '. ${VENV_DIR}/bin/activate && ${PYTEST} tests/test_validation.py'
            }
        }

        stage('Security & Token Tests') {
            steps {
                echo 'Resume/after-Plaid links, rep and partner signatures, IDIQ encryption...'
                sh '. ${VENV_DIR}/bin/activate && ${PYTEST} tests/test_security_tokens.py'
            }
        }

        stage('Document Upload Tests') {
            steps {
                echo 'Statement photos to PDF, per-file failure reporting, sales desktop lookup...'
                sh '. ${VENV_DIR}/bin/activate && ${PYTEST} tests/test_uploads.py tests/test_sales_desktop_docs.py'
            }
        }

        stage('Routes & Admin Tests') {
            steps {
                echo 'Public pages, brand slugs, CSRF, admin login wall...'
                sh '. ${VENV_DIR}/bin/activate && ${PYTEST} tests/test_routes.py tests/test_helpers_and_pdf.py'
            }
        }

        stage('All Tests') {
            steps {
                echo 'Running full test suite with coverage...'
                sh '''
                    . ${VENV_DIR}/bin/activate
                    ${PYTEST} tests/ --junitxml=test-results.xml --cov=app --cov-report=xml --cov-report=html
                '''
            }
        }

        stage('Code Quality') {
            steps {
                echo 'Running code quality checks (advisory)...'
                sh '''
                    . ${VENV_DIR}/bin/activate
                    flake8 app.py tools/ tests/ --max-line-length=120 --ignore=E501,W503,E402 || true
                '''
            }
        }

        stage('Security Scan') {
            steps {
                echo 'Running security scan (advisory)...'
                sh '''
                    . ${VENV_DIR}/bin/activate
                    bandit -r app.py tools/ -f json -o bandit-report.json || true
                    bandit -r app.py tools/ -ll || true
                '''
            }
        }
    }

    post {
        always {
            echo 'Publishing test results...'
            junit allowEmptyResults: true, testResults: 'test-results.xml'
            publishHTML([
                allowMissing: true,
                alwaysLinkToLastBuild: true,
                keepAll: true,
                reportDir: 'htmlcov',
                reportFiles: 'index.html',
                reportName: 'Coverage Report'
            ])
            archiveArtifacts allowEmptyArchive: true, artifacts: 'bandit-report.json, coverage.xml'
        }
        success {
            echo 'Build successful! All tests passed.'
        }
        failure {
            echo 'Build failed! Check the failing stage above.'
        }
    }
}
