"""Eight-week policy scenarios at the observed city population and basket mix."""

from math import sqrt

PILOT = ["Gurugram", "Hyderabad"]
POLICIES = {
    "control": "₹25 for all",
    "observed": "Observed fee mix",
    "free_delivery": "Free for all",
}


def scenario(inputs, policy="control", stores=4, retained=100, extra_rider=0):
    """Project orders before applying any assumed loss of local demand.

    Only the price difference was randomized. Reduced coverage is hypothetical.
    """
    if policy not in POLICIES or stores not in range(1, 5) or not 0 <= retained <= 100:
        raise ValueError("Check the policy, store count and retained demand.")
    d = inputs.copy()
    d["users"] = d.assigned if policy == "observed" else d.population * d.arm.eq(policy)
    d["volume"] = d.users * d.orders_per_user
    d["variable"] = d.users * d.variable_per_user
    # For customer margin M and order count N, extra rider cost r changes M to M - r*N.
    # Preserve the covariance because heavy buyers contribute both orders and margin.
    rider = (d.city.isin(PILOT) & (d.stores > stores)) * extra_rider
    user_variance = d.var_cm + rider**2 * d.var_orders - 2 * rider * d.cov_cm_orders
    d["total_variance"] = d.users**2 * user_variance / d.assigned
    city = d.groupby("city").agg(
        volume=("volume", "sum"),
        variable=("variable", "sum"),
        fixed=("bill", "first"),
        original=("stores", "first"),
        nights=("nights", "first"),
        variance=("total_variance", "sum"),
    )
    changed = city.index.isin(PILOT) & (city.original > stores)
    city["open"] = city.original.where(~changed, stores)
    city["fixed"] *= city.open / city.original
    city.loc[changed, "variable"] -= extra_rider * city.loc[changed, "volume"]
    city["min_retained"] = 100 * city.fixed / city.variable
    city["kept"] = 1.0
    city.loc[changed, "kept"] = retained / 100
    city["orders"] = city.volume * city.kept
    city["cm"] = city.variable * city.kept - city.fixed
    city["density"] = city.orders / (city.open * city.nights)
    city["variance"] *= city.kept**2
    city["half_width"] = 1.96 * city.variance**0.5
    return city


def network_interval(city):
    """Pointwise normal interval for mean CM under fixed scenario assumptions."""
    half = 1.96 * sqrt(city.variance.sum())
    mean = city.cm.sum()
    return mean - half, mean + half
