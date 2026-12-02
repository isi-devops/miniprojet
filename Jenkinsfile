pipeline {
  agent any
  options {
    skipDefaultCheckout(false)
    timestamps()
    disableConcurrentBuilds()
  }

  environment {
    IMAGE_NAME  = 'calculator'
    // Gravités qui font échouer le pipeline
    TRIVY_SEVERITY = 'HIGH,CRITICAL'
    // Cache Trivy partagé entre les builds (volume Docker nommé)
    TRIVY_CACHE = 'trivy-cache'

    DOCKERHUB_REPO = 'oussemaaarifet/calculator'
    VPS_CONTAINER  = 'calculator'
    VPS_USER       = 'deploy'
  }

  stages {

    stage('Checkout') {
      steps { checkout scm }
    }

    stage('Prepare') {
      steps {
        script {
          def safeBranch = env.BRANCH_NAME.toLowerCase().replaceAll('[^a-z0-9_.-]', '-')
          def shortSha   = sh(script: 'git rev-parse --short HEAD', returnStdout: true).trim()
          def tag        = "${safeBranch}-${env.BUILD_NUMBER}-${shortSha}"
          env.IMAGE_TAG  = tag
          env.FULL_IMAGE = "${env.IMAGE_NAME}:${tag}"
          echo "Image cible : ${env.FULL_IMAGE}"
        }
      }
    }

    stage('Sonar Analysis') {
      steps {
        script {
          def scannerHome = tool 'SonarScanner'
          def safeBranch = env.BRANCH_NAME.replaceAll('[^A-Za-z0-9_.:-]', '_')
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

    stage('Quality Gate') {
      steps {
        timeout(time: 5, unit: 'MINUTES') {
          waitForQualityGate abortPipeline: true
        }
      }
    }

    // ---------- Lint du Dockerfile (avant le build) ----------
    stage('Lint Dockerfile (Hadolint)') {
      steps {
        // Le Dockerfile est passé via stdin : pas de problème de chemin
        // quand Jenkins tourne lui-même dans un conteneur.
        sh '''
          docker run --rm -i hadolint/hadolint hadolint \
            --failure-threshold warning \
            --format json - < Dockerfile > hadolint-report.json || HADOLINT_RC=$?
          docker run --rm -i hadolint/hadolint hadolint \
            --failure-threshold warning - < Dockerfile || exit ${HADOLINT_RC:-0}
        '''
      }
      post {
        always { archiveArtifacts artifacts: 'hadolint-report.json', allowEmptyArchive: true }
      }
    }

    // ---------- Build de l'image ----------
    stage('Build Docker Image') {
      steps {
        sh '''
          docker build \
            --pull \
            --label org.opencontainers.image.revision=$(git rev-parse HEAD) \
            --label org.opencontainers.image.source=${GIT_URL:-unknown} \
            -t ${FULL_IMAGE} .
        '''
      }
    }

    // ---------- Scans de l'image (en parallèle) ----------
    stage('Image Security Scans') {
      parallel {

        stage('Trivy - vulnérabilités + secrets') {
          steps {
            sh '''
              # Rapport complet (JSON) pour archivage : ne bloque pas
              docker run --rm \
                -v /var/run/docker.sock:/var/run/docker.sock \
                -v ${TRIVY_CACHE}:/root/.cache/ \
                aquasec/trivy:latest image \
                  --scanners vuln,secret \
                  --format json \
                  --exit-code 0 \
                  ${FULL_IMAGE} > trivy-report.json

              # Rapport lisible + blocage sur HIGH/CRITICAL (CVE avec correctif dispo)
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
            always { archiveArtifacts artifacts: 'trivy-report.json', allowEmptyArchive: true }
          }
        }

        stage('Dockle - bonnes pratiques image') {
          steps {
            sh '''
              # DKL-DI-0005 ignoré : faux positif sur les images Debian récentes
              # (apt-get dist-clean nettoie bien le cache mais Dockle ne le reconnaît pas)
              docker run --rm \
                -v /var/run/docker.sock:/var/run/docker.sock \
                goodwithtech/dockle:latest \
                  --exit-code 1 --exit-level fatal \
                  -i DKL-DI-0005 \
                  ${FULL_IMAGE}
            '''
          }
          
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
            )
        ]) {
            sh '''
                set -e

                echo "Connexion à la VPS OVH..."

                # Vérifier que la clé SSH est autorisée
                ssh -i "$SSH_KEY" \
                    -o BatchMode=yes \
                    -o StrictHostKeyChecking=yes \
                    "$SSH_USER@$VPS_HOST" \
                    "
                    set -e

                    echo 'Téléchargement de la nouvelle image...'

                    docker pull $DOCKERHUB_REPO:$IMAGE_TAG

                    echo 'Arrêt de l ancien conteneur...'

                    docker rm -f $VPS_CONTAINER || true

                    echo 'Démarrage du nouveau conteneur...'

                    docker run -d \
                        --name $VPS_CONTAINER \
                        --restart unless-stopped \
                        $DOCKERHUB_REPO:$IMAGE_TAG

                    echo 'Déploiement terminé.'

                    docker ps --filter name=$VPS_CONTAINER
                    "
            '''
        }
    }
}

        }

        stage('Grype - second avis CVE') {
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

    // ---------- SBOM (inventaire des composants) ----------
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
        always { archiveArtifacts artifacts: 'sbom.cdx.json', allowEmptyArchive: true }
      }
    }

    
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

                # Tag versionné
                docker tag "$FULL_IMAGE" \
                    "$DOCKERHUB_REPO:$IMAGE_TAG"

                # Tag latest
                docker tag "$FULL_IMAGE" \
                    "$DOCKERHUB_REPO:latest"

                # Publication
                docker push "$DOCKERHUB_REPO:$IMAGE_TAG"
                docker push "$DOCKERHUB_REPO:latest"

                docker logout
            '''
        }
    }
}

  }

  post {
    always {
      // Nettoyage de l'image locale pour ne pas saturer le disque
      sh 'docker rmi ${FULL_IMAGE} || true'
    }
    failure { echo 'Pipeline en échec : consultez les rapports archivés (hadolint, trivy).' }
    success { echo "Image ${env.FULL_IMAGE} construite et scannée avec succès." }
  }
}
