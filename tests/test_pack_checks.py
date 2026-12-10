"""Issue #637: the machine checks added to rules of the baseline packs, each on a repository that meets its rule and on
one that does not, with the layouts a rule names (a Groovy build script, a domain exception, a form request)."""

import unittest

from tests.test_machine_checks import PackCheckCases

WORKFLOW = ".github/workflows/ci.yml"


class WebFrameworkCheckTests(PackCheckCases, unittest.TestCase):
    """Django, Rails, Laravel, Symfony, Angular, Vue and Express: CI steps, configuration keys and controller calls."""

    GOOD = {
        WORKFLOW: "jobs:\n  test:\n    steps:\n      - run: python manage.py makemigrations --check --dry-run\n"
                  "      - run: python manage.py check --deploy --settings=shop.settings.production\n"
                  "      - run: bin/brakeman --no-pager\n      - run: composer audit --locked\n"
                  "      - run: vendor/bin/phpstan analyse src\n",
        "shop/forms.py": 'fields = ["name", "email"]\n',
        ".gitignore": "/config/master.key\n/.env.local\n",
        "app/Providers/AppServiceProvider.php": "Model::preventLazyLoading(! $this->app->isProduction());\n",
        "app/Http/Controllers/UserController.php": "User::create($request->validated());\n",
        "app/Models/User.php": "protected $fillable = ['name'];\n",
        ".env.prod": "APP_DEBUG=0\n",
        "config/packages/framework.yaml": "framework:\n    csrf_protection: true\n",
        "config/packages/security.yaml": "security:\n    access_decision_manager:\n        strategy: affirmative\n",
        "angular.json": '{"projects": {"web": {"architect": {"build": {"configurations": {"production": {"budgets": '
                        '[{"type": "initial", "maximumWarning": "500kB", "maximumError": "1MB"}]}}}}}}}',
        "tsconfig.json": '{"angularCompilerOptions": {"strictTemplates": true}}',
        "package.json": '{"engines": {"node": ">=22"}, "scripts": {"type-check": "vue-tsc --noEmit"}, '
                        '"dependencies": {"helmet": "^8.1.0"}, "devDependencies": {"eslint-plugin-vue": "^10.0.0"}}',
    }
    BAD = {
        WORKFLOW: "jobs:\n  test:\n    steps:\n      - run: python manage.py test\n      - run: composer install\n",
        "shop/forms.py": 'fields = "__all__"\n',
        ".gitignore": "/tmp\n",
        "app/Providers/AppServiceProvider.php": "Model::unguard();\n",
        "app/Http/Controllers/UserController.php": "$user->fill($request->all())->save();\n",
        "app/Models/User.php": "protected $guarded = [];\n",
        ".env.prod": "APP_DEBUG=1\n",
        "config/packages/framework.yaml": "framework:\n    csrf_protection: false\n",
        "config/packages/security.yaml": "security:\n    access_decision_manager:\n        allow_if_all_abstain: true\n",
        "angular.json": '{"projects": {"web": {"architect": {"build": {}}}}}',
        "tsconfig.json": '{"angularCompilerOptions": {"strictTemplates": false}}',
        "package.json": '{"name": "shop"}',
    }
    CHECKED = {
        "django": ["commit-migrations-with-models", "pass-deployment-checks", "list-form-fields-explicitly"],
        "rails": ["scan-with-brakeman", "ignore-master-key"],
        "laravel": ["use-validated-input", "prevent-lazy-loading", "no-unguarded-models"],
        "symfony": ["audit-composer-dependencies", "keep-debug-off-in-production", "run-static-analysis"],
        "symfony-security": ["deny-when-no-voter-decides", "keep-csrf-protection-enabled", "keep-local-secrets-out-of-git"],
        "angular": ["enforce-bundle-budgets", "no-disabled-strict-templates"],
        "vue": ["key-list-items", "declare-vue-tsc"],
        "express": ["set-security-headers", "declare-node-engines"],
    }
    JUDGED = {
        "django": ["make-data-migrations-reversible", "parameterize-raw-sql", "justify-csrf-exemptions", "bound-query-counts"],
        "rails": ["permit-parameters-explicitly", "write-reversible-migrations", "use-query-placeholders",
                  "keep-master-key-out-of-git", "eager-load-associations"],
        "laravel": ["declare-fillable-attributes", "authorize-with-policies", "write-reversible-migrations",
                    "disable-debug-in-production"],
        "symfony": ["review-doctrine-migrations"],
        "symfony-security": ["protect-urls-with-access-control", "authorize-objects-with-voters",
                             "validate-input-with-constraints", "keep-secrets-in-the-vault"],
        "angular": ["stay-on-supported-major", "avoid-bypassing-sanitization", "pair-xsrf-with-the-server",
                    "keep-strict-templates", "end-subscriptions-with-the-component"],
        "vue": ["type-props-and-emits", "keep-props-one-way", "extract-composables", "avoid-untrusted-html",
                "type-check-single-file-components"],
        "express": ["run-supported-versions", "centralize-error-handling", "harden-session-cookies",
                    "throttle-authentication", "validate-redirect-targets"],
    }

    def test_an_express_service_without_helmet_passes_when_it_disables_x_powered_by(self):
        outcomes = self.outcomes({"package.json": '{"name": "api"}', "src/app.ts": "app.disable('x-powered-by');\n"})
        self.assertEqual(outcomes["express/set-security-headers"], "passed")

    def test_a_form_that_turns_csrf_off_in_its_own_options_is_left_to_the_reviewer(self):
        outcomes = self.outcomes({"src/Form/SearchType.php": "'csrf_protection' => false,\n"})
        self.assertEqual(outcomes["symfony-security/keep-csrf-protection-enabled"], "passed")

    def test_laravel_strict_mode_prevents_lazy_loading(self):
        outcomes = self.outcomes({"app/Providers/AppServiceProvider.php": "Model::shouldBeStrict(! app()->isProduction());\n"})
        self.assertEqual(outcomes["laravel/prevent-lazy-loading"], "passed")


class MobileCheckTests(PackCheckCases, unittest.TestCase):
    """Android, iOS and Flutter: cleartext traffic, release optimization, lint, the privacy manifest and formatting."""

    GOOD = {
        "app/src/main/AndroidManifest.xml": '<application android:networkSecurityConfig="@xml/network_security_config" />',
        "app/src/main/res/xml/network_security_config.xml":
            '<network-security-config>\n  <domain-config cleartextTrafficPermitted="true">\n'
            '    <domain>10.0.2.2</domain>\n  </domain-config>\n</network-security-config>\n',
        "app/build.gradle.kts": "android {\n  buildTypes {\n    release {\n      isMinifyEnabled = true\n"
                                "      isShrinkResources = true\n    }\n  }\n}\n",
        WORKFLOW: "      - run: ./gradlew lintRelease\n      - run: dart format -o none --set-exit-if-changed .\n",
        "App/PrivacyInfo.xcprivacy": "<plist><dict/></plist>\n",
        "App/Info.plist": "<dict></dict>\n",
        "pubspec.lock": "packages: {}\n",
        "analysis_options.yaml": "include: package:flutter_lints/flutter.yaml\n",
    }
    BAD = {
        "app/src/main/AndroidManifest.xml": '<application android:usesCleartextTraffic="true" />',
        "app/src/main/res/xml/network_security_config.xml":
            '<network-security-config>\n  <base-config cleartextTrafficPermitted="true" />\n</network-security-config>\n',
        "app/build.gradle.kts": "android {\n  buildTypes {\n    release {\n      isMinifyEnabled = false\n    }\n  }\n}\n",
        WORKFLOW: "      - run: ./gradlew assembleRelease\n      - run: dart format .\n",
        "App/Info.plist": "<key>NSAllowsArbitraryLoads</key><true/>\n",
        "analysis_options.yaml": "linter:\n  rules: []\n",
    }
    CHECKED = {
        "android-app": ["block-cleartext-traffic", "optimize-release-builds", "pass-android-lint", "no-global-cleartext-traffic"],
        "ios-app": ["maintain-privacy-manifest", "no-arbitrary-loads"],
        "flutter": ["commit-pubspec-lock", "analyze-with-the-flutter-lints", "check-formatting-in-ci"],
    }
    JUDGED = {
        "android-app": ["meet-play-target-api", "declare-exported-explicitly", "request-permissions-in-context"],
        "ios-app": ["write-purpose-strings", "store-secrets-in-keychain", "scope-transport-exceptions", "build-with-required-sdk"],
        "flutter": ["keep-secrets-out-of-the-app", "keep-the-symbols-of-obfuscated-builds", "keep-flutter-and-dependencies-current"],
    }

    def test_cleartext_for_every_domain_fails_even_when_the_manifest_is_clean(self):
        outcomes = self.outcomes({"app/src/main/AndroidManifest.xml": "<application />",
                                  "app/src/main/res/xml/network_security_config.xml":
                                      '<base-config cleartextTrafficPermitted="true">\n</base-config>\n'})
        self.assertEqual(outcomes["android-app/block-cleartext-traffic"], "failed")

    def test_the_groovy_and_the_agp_9_3_scripts_turn_optimization_on(self):
        for script, content in (("app/build.gradle", "release {\n  minifyEnabled true\n}\n"),
                                ("app/build.gradle.kts", "release {\n  optimization {\n    enable = true\n  }\n}\n")):
            with self.subTest(script=script):
                self.assertEqual(self.outcomes({script: content})["android-app/optimize-release-builds"], "passed")

    def test_the_privacy_manifest_of_a_react_native_or_flutter_app_is_found_under_ios(self):
        outcomes = self.outcomes({"ios/Runner/PrivacyInfo.xcprivacy": "<plist><dict/></plist>\n"})
        self.assertEqual(outcomes["ios-app/maintain-privacy-manifest"], "passed")


class ContainerAndCloudCheckTests(PackCheckCases, unittest.TestCase):
    """Container images, AWS access, release inventory, lab performance and ChaosFolk replays in CI."""

    GOOD = {
        "Dockerfile": "FROM python:3.13-slim@sha256:abc AS build\nRUN pip wheel -w /wheels .\n"
                      "FROM python:3.13-slim@sha256:abc\nCOPY --from=build /wheels /wheels\nUSER 10001\n",
        ".dockerignore": ".git\n.env\n*.pem\n",
        ".github/workflows/release.yml":
            "permissions:\n  id-token: write\njobs:\n  release:\n    steps:\n"
            "      - uses: aws-actions/configure-aws-credentials@v5\n        with:\n"
            "          role-to-assume: arn:aws:iam::123456789012:role/deploy\n"
            "      - run: aws accessanalyzer validate-policy --policy-type IDENTITY_POLICY --policy-document file://p.json\n"
            "      - run: syft . -o cyclonedx-json > sbom.json\n      - run: npx @lhci/cli autorun\n"
            "      - run: chaosfolk regression run qa/scenarios/*.json --times 3\n",
        "infra/main.tf": 'resource "aws_iam_role" "app" {}\n',
    }
    BAD = {
        "Dockerfile": 'FROM python:latest\nRUN pip install .\nCMD ["python", "app.py"]\n',
        ".dockerignore": "node_modules\n",
        ".github/workflows/release.yml":
            "jobs:\n  release:\n    steps:\n      - uses: aws-actions/configure-aws-credentials@v5\n        with:\n"
            "          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}\n"
            "          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}\n      - run: npm run build\n",
        "infra/main.tf": 'resource "aws_iam_access_key" "ci" {}\n',
    }
    CHECKED = {
        "container-images": ["run-as-non-root", "separate-build-and-runtime-stages", "trim-the-build-context",
                             "no-latest-base-images"],
        "aws-iam": ["use-temporary-credentials", "validate-policies", "no-iam-user-access-keys"],
        "supply-chain": ["inventory-release-components"],
        "web-performance": ["check-lab-regressions"],
        "chaosfolk-e2e": ["gate-ci-on-replays"],
    }
    JUDGED = {
        "container-images": ["pin-base-images", "pass-secrets-as-mounts"],
        "aws-iam": ["scope-actions-and-resources", "restrict-role-trust", "remove-unused-access"],
        "supply-chain": ["record-build-provenance", "verify-artifact-provenance", "record-required-build-level",
                         "review-before-sharing"],
        "web-performance": ["set-core-web-vitals-targets", "measure-field-data"],
        "chaosfolk-e2e": ["keep-reviewed-scenarios", "use-synthetic-scenario-data", "direct-testers-before-random-users",
                          "replay-in-test-environment", "reset-data-before-trial", "attach-replay-evidence",
                          "replay-after-fix", "isolate-simulated-users", "regenerate-user-sheets"],
    }

    def test_an_access_key_read_from_the_environment_of_a_job_fails(self):
        outcomes = self.outcomes({WORKFLOW: "    env:\n      AWS_SECRET_ACCESS_KEY: ${{ secrets.KEY }}\n"})
        self.assertEqual(outcomes["aws-iam/use-temporary-credentials"], "failed")

    def test_a_service_dockerfile_in_a_subfolder_counts(self):
        outcomes = self.outcomes({"services/api/Dockerfile": "FROM node:24-slim AS build\nFROM node:24-slim\n"
                                                             "COPY --from=build /app /app\nuser node\n"})
        for rule in ("run-as-non-root", "separate-build-and-runtime-stages"):
            with self.subTest(rule=rule):
                self.assertEqual(outcomes[f"container-images/{rule}"], "passed")


class ServiceCheckTests(PackCheckCases, unittest.TestCase):
    """Elixir with Mix and Ktor servers: the Hex audit in CI and HSTS installed in the main sources."""

    GOOD = {
        "mix.lock": "%{}\n",
        WORKFLOW: "      - run: mix compile --warnings-as-errors\n      - run: mix format --check-formatted\n"
                  "      - run: mix hex.audit\n",
        "src/main/kotlin/App.kt": 'install(HSTS) { maxAgeInSeconds = 31536000 }\n'
                                  'install(CORS) { allowHost("app.example.test") }\n',
    }
    BAD = {
        WORKFLOW: "      - run: mix test\n",
        "src/main/kotlin/App.kt": 'install(CORS) { anyHost() }\ncookie<Session>("s", SessionStorageMemory())\n',
    }
    CHECKED = {
        "elixir-mix": ["commit-mix-lock", "fail-the-build-on-warnings", "check-formatting", "audit-hex-dependencies"],
        "ktor-server": ["harden-session-cookies", "serve-https-with-hsts", "restrict-cors-origins"],
    }
    JUDGED = {
        "elixir-mix": [],
        "ktor-server": ["validate-request-bodies", "keep-json-decoding-strict", "authenticate-private-routes"],
    }

    def test_a_mix_alias_runs_the_audit(self):
        outcomes = self.outcomes({"mix.exs": 'defp aliases, do: [ci: ["hex.audit", "test"]]\n'})
        self.assertEqual(outcomes["elixir-mix/audit-hex-dependencies"], "passed")


if __name__ == "__main__":
    unittest.main()
