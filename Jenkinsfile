
pipeline {
    agent any

    options {
        skipDefaultCheckout(false)
        timestamps()
        disableConcurrentBuilds()
    }

    environment {
        IMAGE_NAME     = 'calculator'
        TRIVY_SEVERITY = 'HIGH,CRITICAL'
        TRIVY_CACHE    = 'trivy-cache'

        DOCKERHUB_REPO = 'oussemaaarifet/calculator'
        VPS_CONTAINER  = 'calculator'
    }

    stages {

        // 1. Récupération du code source
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        // 2. Préparation des variables
        stage('Prepare') {
            steps {
                script {
                    def safeBranch = env.BRANCH_NAME
                        .toLowerCase()
                        .replaceAll('[^a-z0-9_.-]', '-')

                    def shortSha = sh(
                        script: 'git rev-parse --short HEAD',
                        returnStdout: true
                    ).trim()

                    env.IMAGE_TAG = "${safeBranch}-${env.BUILD_NUMBER}-${shortSha}"
                    env.FULL_IMAGE = "${env.IMAGE_NAME}:${env.IMAGE_TAG}"

                    echo "Image cible : ${env.FULL_IMAGE}"
                }
            }
        }

        // 3. Analyse SonarQube
        stage('Sonar Analysis') {
            steps {
                script {
                    def scannerHome = tool 'SonarScanner'

                    def safeBranch = env.BRANCH_NAME
                        .replaceAll('[^A-Za-z0-9_.:-]', '_')

                    withSonarQubeEnv('sonarqube') {
                        sh """
                            ${scannerHome}/bin/sonar-scanner \
                              -Dsonar.projectKey=calculator-${safeBranch} \
                              -Dsonar.projectName='calculator (${env.BRANCH_NAME})' \
                              -Dsonar.sources=.
                        """
                    }
                }
            }
        }

        // 4. Vérification du Quality Gate
        stage('Quality Gate') {
            steps {
                timeout(time: 5, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        // 5. Analyse du Dockerfile
        stage('Lint Dockerfile (Hadolint)') {
            steps {
                sh '''
                    set -e

                    docker run --rm -i hadolint/hadolint \
                        hadolint \
                        --failure-threshold warning \
                        --format json - < Dockerfile \
                        > hadolint-report.json
                '''
            }
            post {
                always {
                    archiveArtifacts(
                        artifacts: 'hadolint-report.json',
                        allowEmptyArchive: true
                    )
                }
            }
        }

        // 6. Construction de l'image Docker
        stage('Build Docker Image') {
            steps {
                sh '''
                    set -e

                    docker build \
                        --pull \
                        --label org.opencontainers.image.revision=$(git rev-parse HEAD) \
                        --label org.opencontainers.image.source=${GIT_URL:-unknown} \
                        -t ${FULL_IMAGE} .
                '''
            }
        }

        // 7. Analyses de sécurité en parallèle
        stage('Image Security Scans') {
            parallel {

                // Trivy
                stage('Trivy - Vulnerabilities and Secrets') {
                    steps {
                        sh '''
                            set -e

                            docker run --rm \
                                -v /var/run/docker.sock:/var/run/docker.sock \
                                -v ${TRIVY_CACHE}:/root/.cache/ \
                                aquasec/trivy:latest image \
                                --scanners vuln,secret \
                                --format json \
                                --exit-code 0 \
                                ${FULL_IMAGE} > trivy-report.json

                            docker run --rm \
                                -v /var/run/docker.sock:/var/run/docker.sock \
                                -v ${TRIVY_CACHE}:/root/.cache/ \
                                aquasec/trivy:latest image \
                                --scanners vuln,secret \
                                --severity ${TRIVY_SEVERITY} \
                                --ignore-unfixed \
                                --exit-code 1 \
                                ${FULL_IMAGE}
                        '''
                    }
                    post {
                        always {
                            archiveArtifacts(
                                artifacts: 'trivy-report.json',
                                allowEmptyArchive: true
                            )
                        }
                    }
                }

                // Dockle
                stage('Dockle - Image Best Practices') {
                    steps {
                        sh '''
                            docker run --rm \
                                -v /var/run/docker.sock:/var/run/docker.sock \
                                goodwithtech/dockle:latest \
                                --exit-code 1 \
                                --exit-level fatal \
                                -i DKL-DI-0005 \
                                ${FULL_IMAGE}
                        '''
                    }
                }

                // Grype
                stage('Grype - CVE Verification') {
                    steps {
                        sh '''
                            docker run --rm \
                                -v /var/run/docker.sock:/var/run/docker.sock \
                                anchore/grype:latest \
                                docker:${FULL_IMAGE} \
                                --fail-on high \
                                --only-fixed
                        '''
                    }
                }
            }
        }

        // 8. Génération du SBOM
        stage('SBOM (Syft)') {
            steps {
                sh '''
                    docker run --rm \
                        -v /var/run/docker.sock:/var/run/docker.sock \
                        anchore/syft:latest \
                        docker:${FULL_IMAGE} \
                        -o cyclonedx-json > sbom.cdx.json
                '''
            }
            post {
                always {
                    archiveArtifacts(
                        artifacts: 'sbom.cdx.json',
                        allowEmptyArchive: true
                    )
                }
            }
        }

        // 9. Publication Docker Hub
        stage('Push Docker Hub') {
            when {
                branch 'main'
            }
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-credentials',
                        usernameVariable: 'DOCKER_USER',
                        passwordVariable: 'DOCKER_TOKEN'
                    )
                ]) {
                    sh '''
                        set -e

                        echo "$DOCKER_TOKEN" | docker login \
                            -u "$DOCKER_USER" \
                            --password-stdin

                        docker tag "$FULL_IMAGE" \
                            "$DOCKERHUB_REPO:$IMAGE_TAG"

                        docker tag "$FULL_IMAGE" \
                            "$DOCKERHUB_REPO:latest"

                        docker push "$DOCKERHUB_REPO:$IMAGE_TAG"
                        docker push "$DOCKERHUB_REPO:latest"

                        docker logout
                    '''
                }
            }
        }

        // 10. Déploiement sur VPS OVH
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
                            "DOCKERHUB_REPO='$DOCKERHUB_REPO' \
                             IMAGE_TAG='$IMAGE_TAG' \
                             VPS_CONTAINER='$VPS_CONTAINER' \
                             bash -s" <<'REMOTE_SCRIPT'

                        set -e

                        echo "Téléchargement de la nouvelle image..."

                        docker pull "$DOCKERHUB_REPO:$IMAGE_TAG"

                        echo "Arrêt de l'ancien conteneur..."

                        docker rm -f "$VPS_CONTAINER" || true

                        echo "Démarrage du nouveau conteneur..."

                        docker run -d \
                            --name "$VPS_CONTAINER" \
                            --restart unless-stopped \
                            "$DOCKERHUB_REPO:$IMAGE_TAG"

                        echo "Déploiement terminé."

                        docker ps --filter "name=$VPS_CONTAINER"

                        REMOTE_SCRIPT
                    '''
                }
            }
        }
    }

    // 11. Actions finales
    post {
        always {
            sh '''
                docker rmi "${FULL_IMAGE}" || true
            '''
        }

        failure {
            echo 'Pipeline en échec : consultez les rapports archivés.'
        }

        success {
            echo "Image ${env.FULL_IMAGE} construite, scannée et publiée avec succès."
        }
    }
}
