import React, { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  FileText,
  Image as ImageIcon,
  Loader2,
  Plus,
  Save,
  Sparkles,
  Trash2,
  UploadCloud,
} from "lucide-react";
import {
  OrderStatusBadge,
  ValidationStatusBadge,
} from "../components/StatusBadge";
import {
  extractOrder,
  fetchCustomers,
  fetchOrderById,
  fetchProducts,
  resolveAssetUrl,
  updateDraftOrder,
  uploadOrderDocument,
} from "../services/api";

const SAMPLE_MESSAGES = [
  {
    label: "Hindi + English Mix",
    text: "bhai 50 nos hex bolt M10, 20 washer, kal tak bhej dena",
  },
  {
    label: "English Urgent",
    text: "Sri Balaji Engineering Works - Please send 100 nos Hex Bolt M8 x 30 mm MS 4.6 and 50 nos Plain Washer M8 MS tomorrow. Urgent delivery.",
  },
  {
    label: "Telugu + English Mix",
    text: "Anna Vijaya Fabricators ki 2 box Hex Bolt M12 x 50 mm MS 4.6 repu pampinchandi",
  },
];

export default function NewOrder() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const initialMode =
    searchParams.get("mode") === "image" || searchParams.get("mode") === "pdf"
      ? "file"
      : "text";
  const editOrderId = searchParams.get("orderId");

  const [activeTab, setActiveTab] = useState(initialMode);
  const [message, setMessage] = useState("");
  const [uploadMeta, setUploadMeta] = useState(null);
  const [localPreviewUrl, setLocalPreviewUrl] = useState("");
  const [uploading, setUploading] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const [products, setProducts] = useState([]);
  const [customers, setCustomers] = useState([]);
  const [draftResult, setDraftResult] = useState(null);

  // Editable form state
  const [customerId, setCustomerId] = useState("");
  const [customerNameRaw, setCustomerNameRaw] = useState("");
  const [deliveryDate, setDeliveryDate] = useState("");
  const [deliveryNotes, setDeliveryNotes] = useState("");
  const [items, setItems] = useState([]);

  useEffect(() => {
    fetchProducts().then(setProducts).catch(() => {});
    fetchCustomers().then(setCustomers).catch(() => {});
  }, []);

  const hydrateEditorFromOrder = (res) => {
    const ord = res.order || res;
    setDraftResult(res.order ? res : { order: ord, candidates_by_item_id: {} });
    setCustomerId(ord.customer_id ? String(ord.customer_id) : "");
    setCustomerNameRaw(ord.customer_id ? "" : ord.customer_name || "");
    setDeliveryDate(ord.delivery_date || "");
    setDeliveryNotes(ord.delivery_notes || "");
    setItems(
      (ord.items || []).map((it) => ({
        id: it.id,
        product_id: it.product_id || "",
        product_name: it.product_name,
        raw_product_name: it.raw_product_name,
        sku: it.sku || "",
        quantity: it.quantity ?? "",
        unit: it.unit || "",
        notes: it.notes || "",
        validation_status: it.validation_status,
        validation_message: it.validation_message,
      }))
    );
  };

  useEffect(() => {
    if (editOrderId) {
      fetchOrderById(editOrderId)
        .then((ord) => {
          setMessage(ord.original_message || "");
          hydrateEditorFromOrder({ order: ord, candidates_by_item_id: {} });
        })
        .catch(() => setError("Could not load requested draft order."));
    }
  }, [editOrderId]);

  const handleFileChange = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError("");
    setSuccessMsg("");
    setUploading(true);
    if (file.type.startsWith("image/")) {
      setLocalPreviewUrl(URL.createObjectURL(file));
    } else {
      setLocalPreviewUrl("");
    }
    try {
      const res = await uploadOrderDocument(file);
      setUploadMeta(res);
      setMessage(res.extracted_text || "");
      if (!res.is_readable) {
        setError(
          "Document appears unreadable or blank. Please review or re-upload a clearer file."
        );
      }
    } catch (err) {
      setUploadMeta(null);
      setError(
        err.response?.data?.detail || "Failed to upload and extract document."
      );
    } finally {
      setUploading(false);
    }
  };

  const handleProcessOrder = async (e) => {
    e.preventDefault();
    if (!message.trim()) {
      setError("Please enter a customer message or upload a readable document.");
      return;
    }
    setError("");
    setSuccessMsg("");
    setProcessing(true);
    try {
      const res = await extractOrder({
        message: message.trim(),
        source_type: uploadMeta?.source_type || "text",
        source_file_path: uploadMeta?.file_url || null,
        unreadable_sections: uploadMeta?.unreadable_sections || [],
      });
      hydrateEditorFromOrder(res);
      setSuccessMsg(
        `Draft ${res.order.order_number} extracted and saved to SQLite.`
      );
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "AI order extraction failed. Check backend/Gemini configuration."
      );
    } finally {
      setProcessing(false);
    }
  };

  const handleProductSelect = (index, productIdStr) => {
    const prod = products.find((p) => String(p.id) === String(productIdStr));
    setItems((prev) =>
      prev.map((it, idx) => {
        if (idx !== index) return it;
        if (!prod) {
          return { ...it, product_id: "", sku: "" };
        }
        return {
          ...it,
          product_id: prod.id,
          product_name: prod.item_name,
          sku: prod.sku,
          unit: it.unit || "",
        };
      })
    );
  };

  const handleItemChange = (index, field, value) => {
    setItems((prev) =>
      prev.map((it, idx) => (idx === index ? { ...it, [field]: value } : it))
    );
  };

  const handleAddItem = () => {
    setItems((prev) => [
      ...prev,
      {
        id: `new-${Date.now()}`,
        product_id: "",
        product_name: "",
        raw_product_name: "",
        sku: "",
        quantity: 1,
        unit: "nos",
        notes: "",
        validation_status: "Needs Review",
        validation_message: "Select a catalog product and save.",
      },
    ]);
  };

  const handleRemoveItem = (index) => {
    setItems((prev) => prev.filter((_, idx) => idx !== index));
  };

  const handleSaveDraft = async () => {
    if (!draftResult?.order?.id) return;
    setSaving(true);
    setError("");
    setSuccessMsg("");
    try {
      const payload = {
        customer_id: customerId ? Number(customerId) : null,
        customer_name_raw: customerId ? null : customerNameRaw || null,
        delivery_date: deliveryDate || null,
        delivery_notes: deliveryNotes || null,
        items: items.map((it) => ({
          product_id: it.product_id ? Number(it.product_id) : null,
          product_name: it.product_name || it.raw_product_name || "Unspecified",
          raw_product_name: it.raw_product_name || it.product_name || "",
          sku: it.sku || null,
          quantity:
            it.quantity !== "" && it.quantity !== null
              ? Number(it.quantity)
              : null,
          unit: it.unit || null,
          notes: it.notes || null,
        })),
      };
      const res = await updateDraftOrder(draftResult.order.id, payload);
      hydrateEditorFromOrder(res);
      setSuccessMsg(
        `Draft ${res.order.order_number} updated and re-validated in SQLite.`
      );
    } catch (err) {
      setError(
        err.response?.data?.detail || "Failed to save and re-validate draft."
      );
    } finally {
      setSaving(false);
    }
  };

  const currentOrder = draftResult?.order;
  const candidatesMap = draftResult?.candidates_by_item_id || {};

  return (
    <div className="space-y-5 max-w-6xl">
      {/* Input Card */}
      <div className="bg-white rounded-2xl p-6 shadow-card border border-slate-100">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
          <div>
            <h2 className="text-lg font-bold text-navy-900">
              New Order Intake
            </h2>
            <p className="text-xs text-slate-500">
              Capture WhatsApp messages, handwritten order images, or PDF
              purchase orders.
            </p>
          </div>
          <div className="inline-flex rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => setActiveTab("text")}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                activeTab === "text"
                  ? "bg-white text-navy-900 shadow-sm"
                  : "text-slate-600 hover:text-navy-900"
              }`}
            >
              Method A: Text Message
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("file")}
              className={`px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                activeTab === "file"
                  ? "bg-white text-navy-900 shadow-sm"
                  : "text-slate-600 hover:text-navy-900"
              }`}
            >
              Method B: Image / PDF Upload
            </button>
          </div>
        </div>

        <form onSubmit={handleProcessOrder} className="space-y-4">
          {activeTab === "file" && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="border-2 border-dashed border-slate-200 rounded-2xl p-6 text-center flex flex-col items-center justify-center">
                <UploadCloud className="w-9 h-9 text-brand-500 mb-2" />
                <p className="text-sm font-semibold text-slate-700">
                  Upload Handwritten Order Image or PDF
                </p>
                <p className="text-xs text-slate-400 mt-1 mb-4">
                  Supported: JPG, JPEG, PNG, PDF (max 10 MB)
                </p>
                <label className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 text-white text-xs font-semibold cursor-pointer">
                  {uploading ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <ImageIcon className="w-4 h-4" />
                  )}
                  <span>{uploading ? "Extracting..." : "Choose File"}</span>
                  <input
                    type="file"
                    accept=".jpg,.jpeg,.png,.pdf"
                    onChange={handleFileChange}
                    className="hidden"
                  />
                </label>
                {uploadMeta && (
                  <div className="mt-3 inline-flex items-center gap-2 px-3 py-1.5 rounded-lg bg-slate-100 text-xs font-medium text-slate-700">
                    <FileText className="w-4 h-4 text-brand-600" />
                    <span>
                      {uploadMeta.original_filename} (
                      {uploadMeta.extraction_method})
                    </span>
                  </div>
                )}
              </div>

              <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4 flex flex-col items-center justify-center min-h-[180px]">
                {localPreviewUrl ||
                (uploadMeta?.source_type === "image" && uploadMeta?.file_url) ? (
                  <img
                    src={localPreviewUrl || resolveAssetUrl(uploadMeta.file_url)}
                    alt="Uploaded order preview"
                    className="max-h-52 rounded-lg object-contain border border-slate-200 bg-white"
                  />
                ) : uploadMeta?.source_type === "pdf" ? (
                  <div className="text-center space-y-2">
                    <FileText className="w-10 h-10 text-brand-600 mx-auto" />
                    <div className="text-xs font-semibold text-slate-700">
                      PDF Document Loaded
                    </div>
                    <a
                      href={resolveAssetUrl(uploadMeta.file_url)}
                      target="_blank"
                      rel="noreferrer"
                      className="text-xs text-brand-600 underline"
                    >
                      Open PDF in new tab
                    </a>
                  </div>
                ) : (
                  <span className="text-xs text-slate-400">
                    Uploaded image or PDF preview will appear here.
                  </span>
                )}
              </div>
            </div>
          )}

          {uploadMeta?.unreadable_sections?.length > 0 && (
            <div className="bg-amber-50 border border-amber-200 text-amber-800 px-4 py-3 rounded-xl text-xs flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
              <div>
                <span className="font-semibold">
                  Uncertain / Unreadable Document Sections:
                </span>{" "}
                {uploadMeta.unreadable_sections.join("; ")}
              </div>
            </div>
          )}

          <div className="space-y-2.5">
            <label
              htmlFor="order-message"
              className="block text-xs font-semibold text-slate-700"
            >
              {activeTab === "file"
                ? "Extracted Document Text (editable before AI order parsing)"
                : "Customer Message (English, Hindi, Telugu, or mixed)"}
            </label>
            <textarea
              id="order-message"
              rows={4}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder="Paste customer message here..."
              className="w-full rounded-xl border border-slate-200 p-3.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
            />
            {activeTab === "text" && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-semibold text-slate-500">
                  Quick test examples:
                </span>
                {SAMPLE_MESSAGES.map((s) => (
                  <button
                    key={s.label}
                    type="button"
                    onClick={() => setMessage(s.text)}
                    className="px-2.5 py-1 rounded-full bg-brand-50 text-brand-700 hover:bg-brand-100 text-[11px] font-medium"
                  >
                    {s.label}
                  </button>
                ))}
              </div>
            )}
          </div>

          {error && (
            <div className="bg-rose-50 border border-rose-200 text-rose-700 px-4 py-3 rounded-xl text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {successMsg && (
            <div className="bg-emerald-50 border border-emerald-200 text-emerald-700 px-4 py-3 rounded-xl text-xs flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 shrink-0" />
              <span>{successMsg}</span>
            </div>
          )}

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={processing || uploading}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white text-sm font-semibold transition-colors"
            >
              {processing ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Sparkles className="w-4 h-4" />
              )}
              <span>
                {processing ? "Processing with Gemini..." : "Process Order"}
              </span>
            </button>
          </div>
        </form>
      </div>

      {/* Extracted & Editable Draft Order Review */}
      {currentOrder && (
        <div className="bg-white rounded-2xl p-6 shadow-card border border-slate-100 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-100">
            <div className="flex items-center gap-3">
              <h3 className="text-base font-bold text-navy-900">
                Extracted Order Details — {currentOrder.order_number}
              </h3>
              <OrderStatusBadge status={currentOrder.status} />
            </div>
            <div className="flex items-center gap-4">
              <button
                type="button"
                onClick={() => navigate(`/orders/${currentOrder.id}`)}
                className="text-xs font-semibold text-amber-600 hover:underline"
              >
                Clarify & Follow-up →
              </button>
              <button
                type="button"
                onClick={() => navigate("/")}
                className="text-xs font-semibold text-brand-600 hover:underline"
              >
                View on Dashboard →
              </button>
            </div>
          </div>

          {currentOrder.clarification_question && (
            <div className="bg-amber-50 border border-amber-200 text-amber-900 px-4 py-3 rounded-xl text-xs space-y-1">
              <div className="font-bold flex items-center gap-1.5">
                <AlertTriangle className="w-4 h-4 text-amber-600" />
                <span>Smart Clarification Needed</span>
              </div>
              <p>{currentOrder.clarification_question}</p>
            </div>
          )}

          {/* Customer & Delivery Fields */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
            <div>
              <label className="block font-semibold text-slate-600 mb-1">
                Registered Customer (12 Master Accounts)
              </label>
              <select
                value={customerId}
                onChange={(e) => setCustomerId(e.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2 bg-white"
              >
                <option value="">-- Unmatched / Select Customer --</option>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.customer_id} — {c.company} ({c.preferred_language})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">
                Raw Customer Name (if unmatched)
              </label>
              <input
                type="text"
                value={customerNameRaw}
                onChange={(e) => setCustomerNameRaw(e.target.value)}
                disabled={Boolean(customerId)}
                placeholder="Unidentified"
                className="w-full rounded-xl border border-slate-200 px-3 py-2 disabled:bg-slate-50"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">
                Delivery Date
              </label>
              <input
                type="date"
                value={deliveryDate}
                onChange={(e) => setDeliveryDate(e.target.value)}
                className="w-full rounded-xl border border-slate-200 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-semibold text-slate-600 mb-1">
                Delivery Notes
              </label>
              <input
                type="text"
                value={deliveryNotes}
                onChange={(e) => setDeliveryNotes(e.target.value)}
                placeholder="e.g. Urgent delivery"
                className="w-full rounded-xl border border-slate-200 px-3 py-2"
              />
            </div>
          </div>

          {/* Editable Line Items */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                Order Line Items & Catalog Validation
              </h4>
              <button
                type="button"
                onClick={handleAddItem}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-slate-700"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>Add Item</span>
              </button>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-slate-500 text-[11px] uppercase">
                    <th className="py-2 pr-2">Extracted Text</th>
                    <th className="py-2 px-2">Catalog Product (84 SKUs)</th>
                    <th className="py-2 px-2 w-24">Qty</th>
                    <th className="py-2 px-2 w-24">Unit</th>
                    <th className="py-2 px-2">Validation</th>
                    <th className="py-2 pl-2 text-right">Remove</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {items.map((it, idx) => {
                    const cands = candidatesMap[it.id] || [];
                    const selectedProd = products.find(
                      (p) => String(p.id) === String(it.product_id)
                    );
                    return (
                      <tr key={it.id || idx} className="align-top">
                        <td className="py-2.5 pr-2 text-slate-600">
                          <div className="font-medium">
                            {it.raw_product_name || "—"}
                          </div>
                          {it.validation_message && (
                            <div className="text-[11px] text-slate-400 mt-0.5">
                              {it.validation_message}
                            </div>
                          )}
                        </td>
                        <td className="py-2.5 px-2 min-w-[240px]">
                          <select
                            value={it.product_id || ""}
                            onChange={(e) =>
                              handleProductSelect(idx, e.target.value)
                            }
                            className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 bg-white text-xs"
                          >
                            <option value="">-- Select Catalog SKU --</option>
                            {cands.length > 0 && (
                              <optgroup label="Suggested Matches">
                                {cands.map((c) => (
                                  <option key={`c-${c.id}`} value={c.id}>
                                    {c.sku} — {c.item_name}
                                  </option>
                                ))}
                              </optgroup>
                            )}
                            <optgroup label="All Catalog Products">
                              {products.map((p) => (
                                <option key={p.id} value={p.id}>
                                  {p.sku} — {p.item_name}
                                </option>
                              ))}
                            </optgroup>
                          </select>
                        </td>
                        <td className="py-2.5 px-2">
                          <input
                            type="number"
                            min="0.01"
                            step="any"
                            value={it.quantity}
                            onChange={(e) =>
                              handleItemChange(idx, "quantity", e.target.value)
                            }
                            className="w-20 rounded-lg border border-slate-200 px-2 py-1.5"
                          />
                        </td>
                        <td className="py-2.5 px-2">
                          <input
                            type="text"
                            value={it.unit}
                            onChange={(e) =>
                              handleItemChange(idx, "unit", e.target.value)
                            }
                            placeholder={
                              selectedProd
                                ? selectedProd.valid_units_list.join("/")
                                : "nos"
                            }
                            className="w-20 rounded-lg border border-slate-200 px-2 py-1.5"
                          />
                        </td>
                        <td className="py-2.5 px-2">
                          <ValidationStatusBadge
                            status={it.validation_status}
                          />
                        </td>
                        <td className="py-2.5 pl-2 text-right">
                          <button
                            type="button"
                            onClick={() => handleRemoveItem(idx)}
                            className="text-rose-500 hover:text-rose-700 p-1"
                            title="Remove item"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          <div className="flex justify-end gap-3 pt-3 border-t border-slate-100">
            <button
              type="button"
              onClick={handleSaveDraft}
              disabled={saving}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white text-xs font-semibold"
            >
              {saving ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Save className="w-4 h-4" />
              )}
              <span>Save Draft & Re-Validate</span>
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
