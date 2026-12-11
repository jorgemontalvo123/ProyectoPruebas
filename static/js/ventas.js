function renderizarTabla(actualizarPagoContado = true) {
        cuerpoDetalle.innerHTML = "";
        let total = 0;

        carrito.forEach((item, index) => {
            const subtotal = item.precio * item.cantidad;
            total += subtotal;
            const maxStock = obtenerStockMaximo(item.id_producto);

            const fila = document.createElement("tr");
            fila.innerHTML = `
                <td>${item.id_producto}</td>
                <td>${item.nombre}</td>
                <td>$${item.precio}</td>
                <td>
                    <input type="number" class="input-cant-fila" data-index="${index}" 
                           min="1" max="${maxStock}" value="${item.cantidad}" style="width: 70px;">
                </td>
                <td>$${subtotal}</td>
                <td><button type="button" class="btn-quitar" data-index="${index}">X</button></td>
            `;
            cuerpoDetalle.appendChild(fila);
        });

        inputTotal.value = total;
        if (actualizarPagoContado && selectCredito.value === "0") {
            inputValorPagado.value = total;
        }

        // Sincronizar siempre el JSON oculto con el estado actual del carrito
        inputItemsJson.value = JSON.stringify(carrito);
    }