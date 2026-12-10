import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  Loader2,
  Plus,
  ShieldCheck,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react';
import { apiRequest } from '../api/client';
import MapPicker from '../components/MapPicker';
import { ITEM_CATEGORIES, resolveImageUrl } from '../utils/itemHelpers';

function defaultLocalDatetime() {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 16);
}

export default function ReportItemPage() {
  const navigate = useNavigate();

  const [itemType, setItemType] = useState('lost');
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('wallet_bag');
  const [description, setDescription] = useState('');
  const [eventDatetime, setEventDatetime] = useState(defaultLocalDatetime);
  const [address, setAddress] = useState('');
  const [coords, setCoords] = useState({ lat: 28.6139, lng: 77.209 });

  // Photo & AI tags
  const [imageUrl, setImageUrl] = useState('');
  const [uploadingImage, setUploadingImage] = useState(false);
  const [tags, setTags] = useState([]);
  const [tagInput, setTagInput] = useState('');

  // Found item private verification
  const [finderPrivateNotes, setFinderPrivateNotes] = useState('');
  const [questions, setQuestions] = useState([{ question: '', expected_answer: '' }]);
  const [suggestingQuestions, setSuggestingQuestions] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  async function handleImageChange(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingImage(true);
    setError('');
    try {
      const formData = new FormData();
      formData.append('file', file);
      const result = await apiRequest('/api/items/upload-image', {
        method: 'POST',
        body: formData,
      });
      setImageUrl(result.image_url);
      if (result.suggested_tags?.length) {
        setTags((prev) => Array.from(new Set([...prev, ...result.suggested_tags])).slice(0, 12));
      }
    } catch (err) {
      setError(err.message || 'Image upload failed.');
    } finally {
      setUploadingImage(false);
    }
  }

  function handleAddTag(e) {
    if (e.key === 'Enter' || e.type === 'click') {
      e.preventDefault();
      const cleaned = tagInput.trim().toLowerCase();
      if (cleaned && !tags.includes(cleaned) && tags.length < 12) {
        setTags([...tags, cleaned]);
      }
      setTagInput('');
    }
  }

  function handleRemoveTag(target) {
    setTags(tags.filter((t) => t !== target));
  }

  function handleLocationSelect({ lat, lng, address: suggestedAddress }) {
    setCoords({ lat, lng });
    if (suggestedAddress && !address.trim()) {
      setAddress(suggestedAddress);
    }
  }

  function updateQuestion(index, field, value) {
    setQuestions((prev) =>
      prev.map((q, idx) => (idx === index ? { ...q, [field]: value } : q))
    );
  }

  function addQuestionRow() {
    if (questions.length < 5) {
      setQuestions((prev) => [...prev, { question: '', expected_answer: '' }]);
    }
  }

  function removeQuestionRow(index) {
    setQuestions((prev) => prev.filter((_, idx) => idx !== index));
  }

  async function handleSuggestQuestions() {
    setSuggestingQuestions(true);
    setError('');
    try {
      const suggestions = await apiRequest('/api/claims/suggest-questions', {
        method: 'POST',
        body: JSON.stringify({
          title: title.trim() || 'Found item',
          category,
          description: description.trim(),
          finder_private_notes: finderPrivateNotes.trim(),
          image_url: imageUrl || null,
        }),
      });
      if (suggestions.length) {
        setQuestions(
          suggestions.map((s) => ({
            question: s.question,
            expected_answer: s.suggested_answer || '',
          }))
        );
      }
    } catch (err) {
      setError(err.message || 'Could not generate question suggestions.');
    } finally {
      setSuggestingQuestions(false);
    }
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');

    if (!address.trim()) {
      setError('Please enter a location name or landmark.');
      return;
    }

    const validQuestions =
      itemType === 'found'
        ? questions.filter((q) => q.question.trim() && q.expected_answer.trim())
        : [];

    setSubmitting(true);
    try {
      const payload = {
        type: itemType,
        title: title.trim(),
        category,
        description: description.trim(),
        ai_tags: tags,
        image_url: imageUrl || null,
        location: {
          lat: coords.lat,
          lng: coords.lng,
          address: address.trim(),
        },
        event_timestamp: new Date(eventDatetime).toISOString(),
        finder_private_notes: itemType === 'found' ? finderPrivateNotes.trim() || null : null,
        verification_questions: validQuestions,
      };

      const created = await apiRequest('/api/items', {
        method: 'POST',
        body: JSON.stringify(payload),
      });
      navigate(`/items/${created.id}`);
    } catch (err) {
      setError(err.message || 'Could not submit report.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <div className="mb-6">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
          File a Lost &amp; Found Report
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Provide accurate photos, descriptions, timestamps, and map coordinates so our AI engine
          can spot matches quickly.
        </p>
      </div>

      {error && (
        <div className="mb-6 flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-3.5 text-sm text-rose-700">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Lost vs Found Toggle */}
        <div className="grid gap-3 sm:grid-cols-2">
          <button
            type="button"
            onClick={() => setItemType('lost')}
            className={`rounded-2xl border p-4 text-left transition ${
              itemType === 'lost'
                ? 'border-rose-500 bg-rose-50/70 ring-2 ring-rose-500/20'
                : 'border-slate-200 bg-white hover:border-slate-300'
            }`}
          >
            <div className="text-sm font-bold text-rose-700">I Lost Something</div>
            <div className="mt-0.5 text-xs text-slate-600">
              Report an item you misplaced and get alerted when a match appears.
            </div>
          </button>

          <button
            type="button"
            onClick={() => setItemType('found')}
            className={`rounded-2xl border p-4 text-left transition ${
              itemType === 'found'
                ? 'border-emerald-500 bg-emerald-50/70 ring-2 ring-emerald-500/20'
                : 'border-slate-200 bg-white hover:border-slate-300'
            }`}
          >
            <div className="text-sm font-bold text-emerald-700">I Found Something</div>
            <div className="mt-0.5 text-xs text-slate-600">
              Report a found item and protect it with hidden ownership verification questions.
            </div>
          </button>
        </div>

        {/* Photo & AI Tags */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-base font-semibold text-slate-900">1. Photo &amp; AI Tags</h2>
          <div className="mt-4 grid gap-6 sm:grid-cols-2 sm:items-start">
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50/70 p-6 text-center transition hover:border-indigo-400 hover:bg-indigo-50/30">
              {uploadingImage ? (
                <div className="flex flex-col items-center gap-2 py-6">
                  <Loader2 className="h-7 w-7 animate-spin text-indigo-600" />
                  <span className="text-xs font-medium text-slate-600">
                    Uploading &amp; extracting AI tags...
                  </span>
                </div>
              ) : imageUrl ? (
                <div className="relative w-full">
                  <img
                    src={resolveImageUrl(imageUrl)}
                    alt="Item preview"
                    className="h-44 w-full rounded-xl object-cover"
                  />
                  <span className="mt-2 inline-block text-xs font-medium text-indigo-600">
                    Click to replace photo
                  </span>
                </div>
              ) : (
                <>
                  <UploadCloud className="h-8 w-8 text-indigo-500" />
                  <span className="mt-2 text-sm font-semibold text-slate-700">
                    Upload Item Photo
                  </span>
                  <span className="mt-1 text-xs text-slate-500">
                    JPEG, PNG, or WebP up to 8 MB
                  </span>
                </>
              )}
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp,image/gif"
                onChange={handleImageChange}
                className="hidden"
              />
            </label>

            <div>
              <label className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600">
                <Sparkles className="h-3.5 w-3.5 text-indigo-600" />
                Descriptive Tags
              </label>
              <p className="mt-1 text-xs text-slate-500">
                Auto-suggested from your photo. Add color, brand, or material tags.
              </p>

              <div className="mt-3 flex gap-2">
                <input
                  type="text"
                  value={tagInput}
                  onChange={(e) => setTagInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') handleAddTag(e);
                  }}
                  placeholder="e.g. leather, sony, scratched"
                  className="flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                />
                <button
                  type="button"
                  onClick={handleAddTag}
                  className="rounded-xl bg-slate-100 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-200"
                >
                  Add
                </button>
              </div>

              <div className="mt-3 flex flex-wrap gap-1.5">
                {tags.map((tag) => (
                  <span
                    key={tag}
                    className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700"
                  >
                    #{tag}
                    <button
                      type="button"
                      onClick={() => handleRemoveTag(tag)}
                      className="text-indigo-400 hover:text-indigo-700"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                ))}
              </div>
            </div>
          </div>
        </div>

        {/* Item Details */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-base font-semibold text-slate-900">2. Item Details &amp; Timestamp</h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Item Title
              </label>
              <input
                type="text"
                required
                minLength={3}
                maxLength={120}
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Black Leather Bifold Wallet or Silver AirPods Pro"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Category
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500"
              >
                {ITEM_CATEGORIES.map((c) => (
                  <option key={c.value} value={c.value}>
                    {c.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Date &amp; Time {itemType === 'lost' ? 'Lost' : 'Found'}
              </label>
              <input
                type="datetime-local"
                required
                value={eventDatetime}
                onChange={(e) => setEventDatetime(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Public Description
              </label>
              <textarea
                required
                minLength={10}
                maxLength={2000}
                rows={3}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder={
                  itemType === 'found'
                    ? 'Describe general appearance & where you found it (keep secret identifying marks in Section 4 below).'
                    : 'Describe distinguishing features, stickers, scratches, or brand details...'
                }
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>
          </div>
        </div>

        {/* Map & Location */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs">
          <h2 className="text-base font-semibold text-slate-900">3. Geographical Location</h2>
          <div className="mt-4 space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Location Name / Landmark
              </label>
              <input
                type="text"
                required
                value={address}
                onChange={(e) => setAddress(e.target.value)}
                placeholder="e.g. Central Library North Gate, Main Campus"
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>

            <MapPicker
              lat={coords.lat}
              lng={coords.lng}
              onLocationSelect={handleLocationSelect}
            />
          </div>
        </div>

        {/* Private Verification Setup for Found Items */}
        {itemType === 'found' && (
          <div className="rounded-2xl border border-indigo-200 bg-indigo-50/40 p-6">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex items-start gap-2.5">
                <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-indigo-600" />
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    4. Ownership Verification (Private &amp; Hidden)
                  </h2>
                  <p className="mt-0.5 text-xs text-slate-600">
                    These questions and answers are stored securely on the backend and never shown on
                    the public board. Only a legitimate claimant can answer them.
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={handleSuggestQuestions}
                disabled={suggestingQuestions}
                className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-300 bg-white px-3 py-1.5 text-xs font-semibold text-indigo-700 shadow-xs transition hover:bg-indigo-50 disabled:opacity-60"
              >
                {suggestingQuestions ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Sparkles className="h-3.5 w-3.5" />
                )}
                AI Suggest Questions
              </button>
            </div>

            <div className="mt-4 space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Private Finder Notes (Optional)
                </label>
                <input
                  type="text"
                  value={finderPrivateNotes}
                  onChange={(e) => setFinderPrivateNotes(e.target.value)}
                  placeholder="e.g. Contains a gym pass for 'Gold Gym' and a red keychain"
                  className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>

              <div className="space-y-3">
                {questions.map((q, idx) => (
                  <div
                    key={idx}
                    className="grid gap-3 rounded-xl border border-slate-200 bg-white p-3.5 sm:grid-cols-12"
                  >
                    <div className="sm:col-span-6">
                      <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-500">
                        Verification Question #{idx + 1}
                      </label>
                      <input
                        type="text"
                        value={q.question}
                        onChange={(e) => updateQuestion(idx, 'question', e.target.value)}
                        placeholder="e.g. What sticker is inside the flap?"
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-indigo-500"
                      />
                    </div>
                    <div className="sm:col-span-5">
                      <label className="mb-1 block text-[11px] font-semibold uppercase text-slate-500">
                        Expected Answer
                      </label>
                      <input
                        type="text"
                        value={q.expected_answer}
                        onChange={(e) => updateQuestion(idx, 'expected_answer', e.target.value)}
                        placeholder="e.g. Blue star sticker"
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm outline-none focus:border-indigo-500"
                      />
                    </div>
                    <div className="flex items-end justify-end sm:col-span-1">
                      {questions.length > 1 && (
                        <button
                          type="button"
                          onClick={() => removeQuestionRow(idx)}
                          className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                          aria-label="Remove question"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}

                {questions.length < 5 && (
                  <button
                    type="button"
                    onClick={addQuestionRow}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Add another verification question
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        <div className="flex justify-end gap-3">
          <button
            type="button"
            onClick={() => navigate('/explore')}
            className="rounded-xl border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting || uploadingImage}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white shadow-sm shadow-indigo-600/20 transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting && <Loader2 className="h-4 w-4 animate-spin" />}
            Submit {itemType === 'lost' ? 'Lost' : 'Found'} Report
          </button>
        </div>
      </form>
    </div>
  );
}
