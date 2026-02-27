# Testing Strategy — Creative Storyteller

## 1. Testing Pyramid

```
        /‾‾‾‾‾‾‾‾‾\
       /   E2E (5)  \        Playwright browser tests
      /_______________\
     /  Integration (15) \    Real APIs, FFmpeg, GCS
    /_____________________ \
   /     Unit Tests (50+)    \  Mocked, fast, isolated
  /___________________________\
```

---

## 2. Unit Tests (Day 2–9, ongoing)

All external APIs mocked. Target: **>80% coverage**.

### 2.1 Agent Tests

```python
# tests/unit/agents/test_intake_agent.py
class TestIntakeAgent:
    async def test_extracts_info_from_detailed_prompt(self):
        """Prompt with theme, style, tone → no questions needed."""
        prompt = "Cyberpunk noir story, dark blue palette, deep male voice"
        result = await intake_agent.analyze_prompt(prompt)
        assert len(result.questions) == 0  # All info provided

    async def test_asks_questions_for_vague_prompt(self):
        """Vague prompt → asks relevant questions only."""
        result = await intake_agent.analyze_prompt("Tell me a story")
        assert 1 <= len(result.questions) <= 5
        assert any(q.id == "theme" for q in result.questions)

    async def test_never_asks_more_than_5_questions(self):
        result = await intake_agent.analyze_prompt("Make a video")
        assert len(result.questions) <= 5

    async def test_provides_auto_choose_option(self):
        result = await intake_agent.analyze_prompt("Make something cool")
        for q in result.questions:
            assert "Auto" in [o.label for o in q.options]

# tests/unit/agents/test_director_agent.py
class TestDirectorAgent:
    async def test_script_has_valid_structure(self):
        script = await director.generate_script(full_context)
        assert script.title
        assert len(script.scenes) >= 1
        assert all(s.duration_seconds == 8 for s in script.scenes)

    async def test_scene_prompts_include_background(self):
        script = await director.generate_script(context_with_theme)
        for scene in script.scenes:
            assert context_with_theme["theme"] in scene.visual_description

    async def test_revision_preserves_accepted_scenes(self):
        feedback = FeedbackAction(action="modify", target_scene=2)
        revised = await director.revise_script(script, feedback)
        assert revised.scenes[0] == script.scenes[0]  # Scene 1 unchanged
        assert revised.scenes[1] != script.scenes[1]  # Scene 2 changed

# tests/unit/agents/test_video_agent.py
class TestVideoAgent:
    async def test_first_clip_uses_text_to_video(self):
        clip = await video_agent.generate_clip(scene=1, last_frame=None)
        assert mock_veo.called_with_text_prompt  # No image input

    async def test_subsequent_clips_use_last_frame(self):
        clip = await video_agent.generate_clip(scene=2, last_frame=b"frame_data")
        assert mock_veo.called_with_image  # Image-to-video mode

    async def test_enhanced_prompt_includes_story_summary(self):
        clip = await video_agent.generate_clip(scene=3, last_frame=b"x")
        assert "story so far" in mock_veo.last_prompt.lower()
```

### 2.2 Service Tests

```python
# tests/unit/services/test_video_stitcher.py
class TestVideoStitcher:
    def test_single_clip_returns_as_is(self):
        result = stitcher.stitch([clip1])
        assert result == clip1  # No stitching needed

    def test_two_clips_with_crossfade(self):
        result = stitcher.stitch([clip1, clip2], transition="fade", duration=0.5)
        assert_ffmpeg_called_with("xfade=transition=fade:duration=0.5:offset=7.5")

    def test_three_clips_chains_xfades(self):
        result = stitcher.stitch([clip1, clip2, clip3])
        assert ffmpeg_call_count == 2  # Two xfade operations chained

    def test_audio_muxing(self):
        result = stitcher.stitch_with_audio(video, audio_track)
        assert_ffmpeg_called_with("-i video -i audio")

# tests/unit/services/test_storage.py
class TestStorageService:
    async def test_upload_returns_signed_url(self):
        url = await storage.upload(b"data", "test.mp4")
        assert url.startswith("https://storage.googleapis.com")

    async def test_upload_organizes_by_session(self):
        await storage.upload(b"data", "clip.mp4", session_id="abc")
        assert mock_gcs.uploaded_to("sessions/abc/clip.mp4")
```

### 2.3 Provider Tests

```python
# tests/unit/models/test_provider_factory.py
class TestProviderFactory:
    def test_creates_gemini_by_default(self):
        provider = ProviderFactory.create("gemini")
        assert isinstance(provider, GeminiProvider)

    def test_creates_openai_provider(self):
        provider = ProviderFactory.create("openai")
        assert isinstance(provider, OpenAIProvider)

    def test_openai_does_not_support_video(self):
        provider = ProviderFactory.create("openai")
        assert not provider.supports(ModelCapability.VIDEO_GEN)

    def test_local_only_supports_text(self):
        provider = ProviderFactory.create("local")
        assert provider.supports(ModelCapability.TEXT)
        assert not provider.supports(ModelCapability.IMAGE_GEN)
```

---

## 3. Integration Tests (Day 7–10)

Real API calls with test fixtures. Run separately with `--integration` flag.

```python
# tests/integration/test_gemini_generation.py
@pytest.mark.integration
class TestGeminiIntegration:
    async def test_real_text_generation(self):
        provider = GeminiProvider()
        result = await provider.generate_text("Say hello in 5 words")
        assert len(result) > 0

    async def test_real_image_generation(self):
        provider = GeminiProvider()
        image = await provider.generate_image("A red sunset over mountains")
        assert len(image) > 1000  # Valid image bytes

    async def test_real_tts_generation(self):
        provider = GeminiProvider()
        audio = await provider.generate_speech("Hello, this is a test.")
        assert len(audio) > 1000  # Valid audio bytes

# tests/integration/test_ffmpeg_stitching.py
@pytest.mark.integration
class TestFFmpegIntegration:
    def test_real_crossfade_stitching(self, sample_clips):
        """Uses actual FFmpeg binary with test video files."""
        result = stitcher.stitch(sample_clips, transition="fade")
        assert os.path.exists(result.path)
        assert get_video_duration(result.path) > 14  # 2 clips - overlap

    def test_last_frame_extraction(self, sample_clip):
        frame = extract_last_frame(sample_clip)
        assert len(frame) > 0
        assert is_valid_image(frame)

# tests/integration/test_gcs_storage.py
@pytest.mark.integration
class TestGCSIntegration:
    async def test_upload_and_download(self):
        url = await storage.upload(b"test_data", "test/file.txt")
        data = await storage.download(url)
        assert data == b"test_data"
```

---

## 4. E2E Tests (Day 10)

Playwright browser tests simulating real user flows.

```python
# tests/e2e/test_full_story_flow.py
class TestFullStoryFlow:
    async def test_complete_generation_flow(self, page):
        """User submits prompt → answers questions → gets final video."""
        await page.goto(BASE_URL)
        
        # Submit prompt
        await page.fill("#prompt-input", "A magical forest adventure")
        await page.click("#generate-btn")
        
        # Answer intake questions
        await page.wait_for_selector("[data-testid='question-flow']")
        questions = await page.query_selector_all(".question-card")
        assert len(questions) <= 5
        for q in questions:
            await q.query_selector(".option-auto").click()
        await page.click("#submit-answers")
        
        # Verify streaming content
        await page.wait_for_selector("[data-testid='story-text']", timeout=30000)
        await page.wait_for_selector("[data-testid='scene-image']", timeout=60000)
        
        # Wait for final video
        await page.wait_for_selector("[data-testid='final-video']", timeout=300000)
        video = await page.query_selector("video")
        assert video is not None

    async def test_feedback_modify_flow(self, page):
        """Generate → Modify scene 2 → Accept."""
        # ... generate initial content ...
        
        await page.wait_for_selector("[data-testid='feedback-panel']")
        await page.click("[data-testid='modify-btn']")
        await page.fill("#modification-input", "Make the sky purple")
        await page.select_option("#target-scene", "2")
        await page.click("#submit-modification")
        
        # Verify regeneration of scene 2 only
        await page.wait_for_selector("[data-testid='regenerating-scene-2']")
        await page.wait_for_selector("[data-testid='feedback-panel']")
        await page.click("[data-testid='accept-btn']")
        
        await page.wait_for_selector("[data-testid='finalized']")

    async def test_pause_and_resume(self, page):
        """Pause mid-generation → Close → Reopen → Resume."""
        # Start generation
        # ... submit prompt, answer questions ...
        
        # Pause
        await page.wait_for_selector("[data-testid='feedback-panel']")
        await page.click("[data-testid='pause-btn']")
        session_id = await page.text_content("#session-id")
        
        # Simulate closing and reopening
        await page.goto(f"{BASE_URL}/resume/{session_id}")
        await page.wait_for_selector("[data-testid='resumed']")
        
        # Verify state restored
        story_text = await page.text_content("[data-testid='story-text']")
        assert len(story_text) > 0  # Previous content restored
```

---

## 5. Test Infrastructure

### Fixtures

```python
# tests/conftest.py
import pytest

@pytest.fixture
def mock_gemini():
    """Mock Gemini API responses."""
    with patch("app.models.gemini_provider.genai") as mock:
        mock.GenerativeModel.return_value.generate_content.return_value = MockResponse("test")
        yield mock

@pytest.fixture
def sample_clips(tmp_path):
    """Generate small test video clips for FFmpeg tests."""
    clips = []
    for i in range(3):
        path = tmp_path / f"clip_{i}.mp4"
        generate_test_video(path, duration=2, color=f"color{i}")
        clips.append(path)
    return clips

@pytest.fixture
def full_context():
    return {
        "prompt": "A cyberpunk detective story",
        "theme": "Cyberpunk",
        "tone": "Dark and mysterious",
        "colors": ["neon blue", "deep purple", "black"],
        "voice": "deep_male",
        "duration": 30
    }
```

### Running Tests

```bash
# Unit tests only (fast, no API calls)
pytest tests/unit/ -v --cov=app --cov-report=html

# Integration tests (requires API keys and FFmpeg)
pytest tests/integration/ -v -m integration --timeout=120

# E2E tests (requires running app)
npx playwright test tests/e2e/

# All tests with coverage report
pytest tests/ -v --cov=app --cov-report=html --cov-fail-under=80

# CI pipeline
pytest tests/unit/ -v && pytest tests/integration/ -v -m integration
```

### CI Integration (Cloud Build)

```yaml
# deploy/cloudbuild.yaml (test steps)
steps:
  - name: 'python:3.12'
    entrypoint: 'bash'
    args:
      - '-c'
      - |
        pip install -r backend/requirements.txt
        pip install pytest pytest-asyncio pytest-cov
        cd backend
        python -m pytest tests/unit/ -v --cov=app --cov-fail-under=80

  - name: 'node:20'
    entrypoint: 'bash'
    args:
      - '-c'
      - |
        cd frontend
        npm ci
        npm run lint
        npm run build
```
