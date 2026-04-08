// order stuff
var orders = [];
var total = 0;

function process(o) {
    if (o.type == "online") {
        total = 0;
        for (var i = 0; i < o.items.length; i++) {
            total += o.items[i].p * o.items[i].q;
        }
        if (o.code) {
            if (o.code == "SAVE10") {
                total = total * 0.9;
            } else if (o.code == "SAVE20") {
                total = total * 0.8;
            } else if (o.code == "SAVE30") {
                total = total * 0.7;
            }
        }
        if (total > 100) {
            total = total - 10;
        }
        orders.push({id: orders.length + 1, total: total, type: "online", status: "pending"});
        console.log("Email: Your order #" + orders.length + " total is $" + total);
        return orders[orders.length - 1];
    } else if (o.type == "in-store") {
        total = 0;
        for (var i = 0; i < o.items.length; i++) {
            total += o.items[i].p * o.items[i].q;
        }
        if (total > 100) {
            total = total - 10;
        }
        orders.push({id: orders.length + 1, total: total, type: "in-store", status: "completed"});
        console.log("Receipt printed for $" + total);
        return orders[orders.length - 1];
    }
}

function getOrder(id) {
    for (var i = 0; i < orders.length; i++) {
        if (orders[i].id == id) return orders[i];
    }
}

function cancel(id) {
    for (var i = 0; i < orders.length; i++) {
        if (orders[i].id == id) {
            orders[i].status = "cancelled";
            console.log("Email: Order #" + id + " cancelled");
        }
    }
}
