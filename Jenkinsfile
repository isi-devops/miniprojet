
pipeline {
    agent any

    options {
        skipDefaultCheckout(false)
        timestamps()
        disableConcurrentBuilds()
    }

    environment {
        IMAGE_NAME = 'calculator'

        // Gravités qui font échouer le pipeline
        TRIVY_SEVERITY = 'HIGH,CRITICAL'

        // Cache Trivy partagé entre les builds
        TRIVY_CACHE = 'trivy-cache'

        // Dépôt Docker Hub
        DOCKERHUB_REPO = 'oussemaaarifet/calculator'

        // Nom du conteneur sur le VPS
        VPS_CONTAINER = 'calculator'
    }

    stages {

        // ==========================================
        // 1. CHECKOUT
        // ==========================================
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        // ==========================================
        // 2. PREPARE
        // ==========================================
        stage('Prepare') {
            steps {
                script {
                    def safeBranch = (env.BRANCH_NAME ?: 'main')
                        .toLowerCase()
                        .replaceAll(/[^a-z0-9-]/, '-')

                    def shortSha = sh(
                        script: 'git rev-parse --short HEAD',
                        returnStdout: true
                    ).trim()

                    env.IMAGE_TAG = "${safeBranch}-${BUILD_NUMBER}-${shortSha}"
                    env.FULL_IMAGE = "${DOCKERHUB_REPO}:${IMAGE_TAG}"

                    echo "Branche : ${safeBranch}"
                    echo "Commit : ${shortSha}"
                    echo "Image : ${FULL_IMAGE}"
                }
            }
        }

        // ==========================================
        // 3. SONARQUBE ANALYSIS
        // ==========================================
        stage('Sonar Analysis') {
            steps {
                script {
                    def safeBranch = (env.BRANCH_NAME ?: 'main')
                        .toLowerCase()
                        .replaceAll(/[^a-z0-9-]/, '-')

                    def scannerHome = tool 'SonarScanner'

                    withSonarQubeEnv('sonarqube') {
                        sh """
                            ${scannerHome}/bin/sonar-scanner \
                                -Dsonar.projectKey=calculator-${safeBranch} \
                                -Dsonar.projectName=calculator-${safeBranch} \
                                -Dsonar.sources=.
                        """
                    }
                }
            }
        }

        // ==========================================
        // 4. QUALITY GATE
        // ==========================================
        stage('Quality Gate') {
            steps {
                timeout(time: 5, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        // ==========================================
        // 5. HADOLINT
        // ==========================================
        stage('Hadolint') {
            steps {
                sh '''
                    set -e

                    echo "Analyse du Dockerfile avec Hadolint..."

                    docker run --rm -i hadolint/hadolint \
                        --failure-threshold warning \
                        --format json - \
                        < Dockerfile \
                        > hadolint-report.json

                    echo "Analyse Hadolint terminée."
                '''
            }
        }

        // ==========================================
        // 6. DOCKER BUILD
        // ==========================================
        stage('Docker Build') {
            steps {
                sh '''
                    set -e

                    echo "Construction de l'image Docker..."

                    docker build \
                        --pull \
                        --label "org.opencontainers.image.revision=$(git rev-parse HEAD)" \
                        --label "org.opencontainers.image.source=$(git config --get remote.origin.url)" \
                        -t "$FULL_IMAGE" \
                        .

                    echo "Image construite : $FULL_IMAGE"
                '''
            }
        }

        // ==========================================
        // 7. SECURITY SCANS
        // ==========================================
        stage('Security Scans') {
            parallel {

                // ----------------------------------
                // TRIVY
                // ----------------------------------
                stage('Trivy Scan') {
                    steps {
                        sh '''
                            set -e

                            echo "Analyse Trivy : vulnérabilités et secrets..."

                            docker run --rm \
                                -v /var/run/docker.sock:/var/run/docker.sock \
                                -v "$TRIVY_CACHE:/root/.cache/" \
                                aquasec/trivy:latest \
                                image \
                                --scanners vuln,secret \
                                --format json \
                                --output trivy-report.json \
                                --exit-code 0 \
                                "$FULL_IMAGE"

                            echo "Vérification des vulnérabilités HIGH et CRITICAL..."

                            docker run --rm \
                                -v /var/run/docker.sock:/var/run/docker.sock \
                                -v "$TRIVY_CACHE:/root/.cache/" \
                                aquasec/trivy:latest \
                                image \
                                --ignore-unfixed \
                                --severity "$TRIVY_SEVERITY" \
                                --exit-code 1 \
                                "$FULL_IMAGE"

                            echo "Trivy : aucune vulnérabilité bloquante détectée."
                        '''
                    }
                }

                // ----------------------------------
                // DOCKLE
                // ----------------------------------
                stage('Dockle Scan') {
                    steps {
                        sh '''
                            set -e

                            echo "Analyse des bonnes pratiques Docker..."

                            docker run --rm \
                                -v /var/run/docker.sock:/var/run/docker.sock \
                                goodwithtech/dockle:latest \
                                --exit-code 1 \
                                --exit-level fatal \
                                -i DKL-DI-0005 \
                                "$FULL_IMAGE"

                            echo "Analyse Dockle terminée."
                        '''
                    }
                }

                // ----------------------------------
                // GRYPE
                // ----------------------------------
                stage('Grype Scan') {
                    steps {
                        sh '''
                            set -e

                            echo "Analyse des vulnérabilités avec Grype..."

                            docker run --rm \
                                -v /var/run/docker.sock:/var/run/docker.sock \
                                anchore/grype:latest \
                                "docker:$FULL_IMAGE" \
                                --fail-on high \
                                --only-fixed

                            echo "Analyse Grype terminée."
                        '''
                    }
                }
            }
        }

        // ==========================================
        // 8. SBOM GENERATION
        // ==========================================
        stage('SBOM Generation') {
            steps {
                sh '''
                    set -e

                    echo "Génération du SBOM avec Syft..."

                    docker run --rm \
                        -v /var/run/docker.sock:/var/run/docker.sock \
                        anchore/syft:latest \
                        "docker:$FULL_IMAGE" \
                        -o cyclonedx-json \
                        > sbom.cyclonedx.json

                    echo "SBOM généré : sbom.cyclonedx.json"
                '''
            }
        }

        // ==========================================
        // 9. PUSH TO DOCKER HUB
        // ==========================================
        stage('Push to Docker Hub') {
            when {
                branch 'main'
            }

            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'DOCKER_USER',
                        passwordVariable: 'DOCKER_PASS'
                    )
                ]) {
                    sh '''
                        set -e

                        echo "Connexion à Docker Hub..."

                        echo "$DOCKER_PASS" | docker login \
                            -u "$DOCKER_USER" \
                            --password-stdin

                        echo "Tag de l'image latest..."

                        docker tag "$FULL_IMAGE" "$DOCKERHUB_REPO:latest"

                        echo "Publication de l'image versionnée..."

                        docker push "$FULL_IMAGE"

                        echo "Publication de latest..."

                        docker push "$DOCKERHUB_REPO:latest"

                        docker logout

                        echo "Publication Docker Hub terminée."
                    '''
                }
            }
        }

        // ==========================================
        // 10. DEPLOY TO OVH VPS
        // ==========================================
        stage('Deploy to OVH VPS') {
            when {
                branch 'main'
            }

            steps {
                withCredentials([
                    sshUserPrivateKey(
                        credentialsId: 'ovh-vps-ssh',
                        keyFileVariable: 'SSH_KEY',
                        usernameVariable: 'SSH_USER'
                    ),

                    string(
                        credentialsId: 'ovh-vps-host',
                        variable: 'VPS_HOST'
                    ),

                    file(
                        credentialsId: 'ovh-vps-known-hosts',
                        variable: 'KNOWN_HOSTS'
                    )
                ]) {
                    sh '''
                        set -e

                        echo "Connexion à la VPS OVH..."

                        ssh -i "$SSH_KEY" \
                            -o BatchMode=yes \
                            -o StrictHostKeyChecking=yes \
                            -o UserKnownHostsFile="$KNOWN_HOSTS" \
                            "$SSH_USER@$VPS_HOST" \
                            "DOCKERHUB_REPO='$DOCKERHUB_REPO' IMAGE_TAG='$IMAGE_TAG' VPS_CONTAINER='$VPS_CONTAINER' bash -s" <<'REMOTE_SCRIPT'

set -e

echo "Téléchargement de la nouvelle image..."

docker pull "${DOCKERHUB_REPO}:${IMAGE_TAG}"

echo "Arrêt de l'ancien conteneur..."

docker rm -f "${VPS_CONTAINER}" 2>/dev/null || true

echo "Démarrage du nouveau conteneur..."

docker run -d \
    --name "${VPS_CONTAINER}" \
    --restart unless-stopped \
    "${DOCKERHUB_REPO}:${IMAGE_TAG}"

echo "Déploiement terminé."

echo "Vérification du conteneur..."

docker ps --filter "name=${VPS_CONTAINER}"

REMOTE_SCRIPT

                        echo "Déploiement OVH terminé avec succès."
                    '''
                }
            }
        }
    }

    // ==========================================
    // POST ACTIONS
    // ==========================================
    post {

        always {
            script {
                if (env.FULL_IMAGE) {
                    sh '''
                        docker rmi -f "$FULL_IMAGE" || true
                    '''
                }
            }
        }

        success {
            echo 'PIPELINE CI/CD : SUCCÈS !'
        }

        failure {
            echo 'PIPELINE CI/CD : ÉCHEC ! Vérifier les logs Jenkins.'
        }
    }
}
