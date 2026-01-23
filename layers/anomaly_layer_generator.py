import pandas as pd
import pickle
import os
import warnings 


# Define the directory for the pickle files
current_directory = os.path.dirname(os.path.abspath(__file__))
print('current_directory', current_directory)
P = f'{current_directory}/models/'
file_path = './models/salesperson_fraud_rate.pkl'
def a(x):
    b = pd.read_pickle(P + 'salesperson_fraud_rate.pkl')
    return b.get(x, 0)

def c(x):
    d = pd.read_pickle(P + 'cust_state_fraud_rate.pkl')
    return d.get(x, 0)

def e(x):
    f = pd.read_pickle(P + 'customer_city_fraud_rate.pkl')
    return f.get(x, 0)

def g(x):
    with open(P + 'custname_counts.pkl', 'rb') as h:
        i = pickle.load(h)
    j = pd.read_pickle(P + 'processed_df.pkl')
    return i.get(x, 0) / len(j)

def k(x):
    l = pd.read_pickle(P + 'custname_fraud_rate.pkl')
    return l.get(x, 0)

def m(x):
    with open(P + 'dealer_counts.pkl', 'rb') as n:
        o = pickle.load(n)
    p = pd.read_pickle(P + 'processed_df.pkl')
    return o.get(x, 0) / len(p)

def q(x):
    r = pd.read_pickle(P + 'dealer_fraud_rate.pkl')
    return r.get(x, 0)

def s(x):
    t = pd.read_pickle(P + 'wirless_package_label_encoder.pkl')
    try:
        return t.transform([x])[0]
    except ValueError:
        return t.classes_.shape[0] - 1

def u(x):
    v = {'port': 1, 'new': 0, 'upgrade': 2}
    return v.get(x.lower(), -1)

def w(x):
    return int(x == 'True')

def x(y):
    return 1 if 'iphone' in y.lower() or 'apple' in y.lower() else 0

def z(a):
    b = {'hotspot': 0, 'smartphone': 1, 'tablet': 2, 'wearable': 3}
    return b.get(a.lower(), -1)

_iso_forest_cache = None

def _get_isolation_forest():
    global _iso_forest_cache
    if _iso_forest_cache is None:
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', category=UserWarning)
            with open(P + 'isolation_forest_model.pkl', 'rb') as file:
                _iso_forest_cache = pickle.load(file)
    return _iso_forest_cache

def aa(data):
    empty_fields = [k for k, v in data.items() if not v]
    if empty_fields:
        return {"error": f"Empty fields: {', '.join(empty_fields)}"}

    o = pd.to_datetime(data['od'])  # order_date
    om = o.month
    ow = o.weekday()

    s_f = a(data['sn'])  # salesperson_name
    cs_f = c(data['cs'])  # cust_state
    cc_f = e(data['cc'])  # cust_city
    cn_c = g(data['cn'])  # customer_name
    cn_f = k(data['cn'])  # customer_name
    d_c = m(data['dn'])  # dealer_name
    d_f = q(data['dn'])  # dealer_name
    wp = s(data['wp'])  # wirless_package
    t = u(data['tt'])  # Tntype
    ap = w(data['ap'])  # Autopay
    dn = x(data['devicename'])
    dt = z(data['devicetype'])
    


    # print(dt)
    # Create a DataFrame with the input data
    input_data = pd.DataFrame({
        'wp': [wp],  # wirless_package
        'tt': [t],  # Tntype
        'dt': [dt],  # devicetype
        'dn': [dn],  # devicename
        'store_number': [data['store_number']],  # store_number
        'ap': [ap],  # Autopay
        'order_month': [om],  # order_month
        'order_weekday': [ow],  # order_weekday
        's_f': [s_f],  # salesperson_fraud_rate
        'cs_f': [cs_f],  # cust_state_fraud_rate
        'cc_f': [cc_f],  # customer_city_fraud_rate
        'cn_c': [cn_c],  # Custname_Frequency
        'cn_f': [cn_f],  # custname_fraud_rate
        'd_c': [d_c],  # Dealer_Frequency
        'd_f': [d_f]   # Dealer_Fraud_Rate
    })
    iso_forest = _get_isolation_forest()

    p = iso_forest.predict(input_data)
    p = p.tolist()

    summary = f"Transaction on {data['od']} at store {data['sn']} in {data['cc']}, {data['cs']} is {'suspicious' if p[0] == -1 else 'trustworthy'}. Recommendation: {'investigate' if p[0] == -1 else 'no action needed'}."
    reason = "Model detected suspicious activity." if p[0] == -1 else "No suspicious activity detected."

    return {
        "input_data": data,
        "prediction": p,
        "Summary": summary,
        "reason": reason,
        "detail": "Model analyzes transaction features to detect anomalies."
    }
