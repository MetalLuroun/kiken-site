async function getPGImg(){
    let requestOptions = {
        method: 'GET',
        redirect: 'follow',
    };
    let section = document.getElementById('pgimglist');
    await fetch(API_BASE + "/api/picture?page=0&page_size=100&tag=playground", requestOptions)
        .then(response => response.json())
        .then(result => {
            for (let i of result[`images`]){
                let div = document.createElement(`div`);
                div.className = `item`;
                let img = document.createElement(`img`);
                img.src = imageSrc(i[`Url`]);
                img.className = `img`;
                let check = document.createElement(`input`);
                check.type = `checkbox`;
                check.name = `pgimgcheck`;
                check.value = i[`ID`];
                div.appendChild(img);
                div.appendChild(check);
                section.appendChild(div);
            }
        })
        .catch(error => console.log('error', error));
}

async function getWorkImg(){
    let requestOptions = {
        method: 'GET',
        redirect: 'follow',
    };
    let section = document.getElementById('workimglist');
    await fetch(API_BASE + "/api/picture?page=0&page_size=100", requestOptions)
        .then(response => response.json())
        .then(result => {
            //用result替换images
            for (let i of result[`images`]){
                let div = document.createElement(`div`);
                div.className = `item`;
                let img = document.createElement(`img`);
                img.src = imageSrc(i[`Url`]);
                img.className = `img`;
                let check = document.createElement(`input`);
                check.type = `checkbox`;
                check.name = `workimgcheck`;
                check.value = i[`ID`];
                div.appendChild(img);
                div.appendChild(check);
                section.appendChild(div);
            }
        })
        .catch(error => console.log('error', error));
 }
 async function getImgs(){
     await getWorkImg();
     await getPGImg();
 }
async function uploadImage(file, tag) {
    if (!file) return;
    const formData = new FormData();
    if (tag) formData.append("tag", tag);
    formData.append("token", getUploadToken());
    formData.append("file", file);
    const response = await fetch(API_BASE + "/api/picture", { method: "post", body: formData });
    if (response.ok) {
        location.reload();
        return;
    }
    if (response.status === 403) forgetUploadToken();
    const data = await response.json().catch(() => ({}));
    alert("上传失败：" + (data.error || response.status));
}

function uploadWork(event) {
    return uploadImage(event.target.files[0], "");
}

function uploadPg(event) {
    return uploadImage(event.target.files[0], "playground");
}

async function deleteImgs(target) {
    let failed = 0;
    for (const node of document.getElementsByName(target)) {
        if (!node.checked) continue;
        const response = await fetch(`${API_BASE}/api/picture/${node.value}`, {
            method: "DELETE",
            headers: { "Authorization": "Bearer " + getUploadToken() },
        });
        if (response.status === 403) {
            forgetUploadToken();
            alert("管理密钥不正确");
            return;
        }
        if (!response.ok) failed++;
    }
    if (failed) alert(failed + " 张图片删除失败");
    location.reload();
}
