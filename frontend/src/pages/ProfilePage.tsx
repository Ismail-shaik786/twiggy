import React, { useState } from "react";
import { MapPin, Plus, Trash2 } from "lucide-react";
import { api } from "@/services/api";
import { useAppStore } from "@/stores/appStore";
import { CITIES } from "@/lib/utils";

export function ProfilePage() {
  const { user, setUser } = useAppStore();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [phone, setPhone] = useState(user?.phone || "");
  const [city, setCity] = useState(user?.profile?.city || "Bengaluru");
  const [budget, setBudget] = useState(String(user?.profile?.default_budget ?? 500));
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const [label, setLabel] = useState("Home");
  const [line1, setLine1] = useState("");
  const [addrCity, setAddrCity] = useState(user?.profile?.city || "Bengaluru");
  const [pincode, setPincode] = useState("");

  const handleSaveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavedMsg(null);
    await api.updateProfile({
      full_name: fullName,
      phone,
      city,
      default_budget: Number(budget) || 500,
    });
    setUser(await api.me());
    setSavedMsg("Profile updated!");
  };

  const handleAddAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!line1.trim()) return;
    await api.createAddress({
      label,
      line1,
      city: addrCity,
      pincode: pincode || null,
      is_default: true,
    });
    setLine1("");
    setPincode("");
    setUser(await api.me());
  };

  const handleDeleteAddress = async (id: string) => {
    await api.deleteAddress(id);
    setUser(await api.me());
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <h1 className="text-2xl font-extrabold text-ink">Profile & Addresses</h1>

      <form onSubmit={handleSaveProfile} className="rounded-3xl border border-stone-200/80 bg-white p-6 shadow-soft space-y-4">
        <h2 className="text-base font-bold text-ink">Account Details</h2>
        {savedMsg && <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs text-emerald-800">{savedMsg}</div>}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-stone-700 mb-1">Full name</label>
            <input value={fullName} onChange={(e) => setFullName(e.target.value)} className="w-full rounded-xl border border-stone-200 bg-stone-50 px-3.5 py-2.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-stone-700 mb-1">Phone</label>
            <input value={phone} onChange={(e) => setPhone(e.target.value)} className="w-full rounded-xl border border-stone-200 bg-stone-50 px-3.5 py-2.5 text-sm" />
          </div>
          <div>
            <label className="block text-xs font-semibold text-stone-700 mb-1">City</label>
            <select value={city} onChange={(e) => setCity(e.target.value)} className="w-full rounded-xl border border-stone-200 bg-stone-50 px-3.5 py-2.5 text-sm">
              {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-stone-700 mb-1">Default Budget (₹)</label>
            <input type="number" min={50} value={budget} onChange={(e) => setBudget(e.target.value)} className="w-full rounded-xl border border-stone-200 bg-stone-50 px-3.5 py-2.5 text-sm" />
          </div>
        </div>
        <button type="submit" className="rounded-xl bg-brand-600 px-5 py-2.5 text-sm font-bold text-white hover:bg-brand-700">
          Save Profile
        </button>
      </form>

      <div className="rounded-3xl border border-stone-200/80 bg-white p-6 shadow-soft space-y-4">
        <h2 className="text-base font-bold text-ink flex items-center gap-2">
          <MapPin className="h-4 w-4 text-brand-600" /> Saved Delivery Addresses
        </h2>
        <div className="space-y-2.5">
          {(user?.addresses || []).map((a) => (
            <div key={a.id} className="flex items-center justify-between rounded-2xl border border-stone-200 bg-stone-50/70 px-4 py-3 text-sm">
              <div>
                <div className="font-bold text-ink">
                  {a.label} {a.is_default && <span className="ml-1.5 rounded bg-brand-100 px-1.5 py-0.5 text-[10px] font-bold text-brand-700">DEFAULT</span>}
                </div>
                <div className="text-xs text-muted">{a.formatted}</div>
              </div>
              <button onClick={() => handleDeleteAddress(a.id)} className="text-stone-400 hover:text-red-600">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>

        <form onSubmit={handleAddAddress} className="border-t border-stone-100 pt-4 grid grid-cols-1 sm:grid-cols-4 gap-3">
          <input value={label} onChange={(e) => setLabel(e.target.value)} placeholder="Label" className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-sm" />
          <input value={line1} onChange={(e) => setLine1(e.target.value)} placeholder="Street address" required className="sm:col-span-2 rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-sm" />
          <select value={addrCity} onChange={(e) => setAddrCity(e.target.value)} className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-sm">
            {CITIES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <input value={pincode} onChange={(e) => setPincode(e.target.value)} placeholder="Pincode" className="rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-sm" />
          <button type="submit" className="sm:col-span-3 inline-flex items-center justify-center gap-1.5 rounded-xl bg-ink px-4 py-2 text-sm font-bold text-white hover:bg-stone-800">
            <Plus className="h-4 w-4" /> Add Default Address
          </button>
        </form>
      </div>
    </div>
  );
}
